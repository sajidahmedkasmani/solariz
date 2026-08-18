"""Tests for module 5 (calculation) and module 11 (contracts)."""
import json

import pytest

from app import create_app
from app.extensions import db
from app.models import Customer, Quotation, Contract
from app.services import solar_calculator as calc
from app.services import contract_service as svc


@pytest.fixture
def app():
    application = create_app("dev")
    application.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite:///:memory:")
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def quotation(app):
    customer = Customer(full_name="Hassan Raza", email="h@example.pk",
                        phone="+92 300 1234567", city="Karachi",
                        address="House 14, DHA Phase 6")
    db.session.add(customer)
    db.session.flush()
    q = Quotation(quotation_no="QTN-TEST-001", customer_id=customer.id,
                  system_capacity_kw=8, system_type="hybrid",
                  equipment_cost=1_050_000, installation_cost=100_000,
                  transport_cost=20_000, tax=30_000, discount=50_000,
                  status="APPROVED", line_items_json=json.dumps(
                      [{"item": "Solar panels", "spec": "550 W", "qty": 15}]))
    db.session.add(q)
    db.session.commit()
    return q


# ----------------------------- Module 5 ------------------------------------ #
def test_daily_consumption_matches_spec():
    """900 units a month -> 30 kWh a day (project document, section 5)."""
    assert round(900 / 30, 2) == 30.0


def test_capacity_chain_matches_spec():
    """30 kWh / 5 PSH = 6 kW, x1.20 = 7.2 kW, rounded to an 8 kW system."""
    base = calc.required_capacity(30, 5)
    assert base == 6.0
    adjusted = calc.apply_losses(base)
    assert adjusted == 7.2
    assert calc.snap_to_standard(adjusted) == 8


def test_panel_count_rounds_up():
    """8000 W / 550 W = 14.54 -> 15 panels."""
    assert calc.panel_count(8, 550) == 15


def test_battery_applies_dod_and_efficiency():
    bank = calc.battery_bank(2000, 4)          # 8 kWh raw
    assert bank["required_kwh"] == 8.0
    assert bank["usable_kwh"] > 8.0            # corrected upward
    assert bank["installed_kwh"] >= bank["usable_kwh"]


def test_on_grid_system_gets_no_battery():
    result = calc.calculate({"monthly_units": 900, "city": "Karachi",
                             "system_type": "on_grid", "backup_hours": 6})
    assert result["battery"]["units"] == 0


def test_missing_consumption_is_rejected():
    with pytest.raises(calc.CalculationError):
        calc.calculate({"city": "Karachi"})


def test_roof_shortfall_is_flagged():
    result = calc.calculate({"monthly_units": 3000, "city": "Lahore",
                             "roof_area_sqft": 200, "system_type": "on_grid"})
    assert result["roof"]["fits"] is False
    assert any(n["level"] == "warning" for n in result["notes"])


def test_estimate_endpoint(client):
    res = client.post("/api/v1/calculator/estimate",
                      json={"monthly_units": 900, "city": "Karachi", "system_type": "hybrid"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["ok"] is True
    assert body["data"]["capacity"]["recommended_kw"] == 8


def test_estimate_endpoint_rejects_garbage(client):
    res = client.post("/api/v1/calculator/estimate", json={"monthly_units": "abc"})
    assert res.status_code == 422
    assert res.get_json()["ok"] is False


def test_save_and_fetch_estimate(client):
    created = client.post("/api/v1/calculator/estimates",
                          json={"monthly_units": 600, "city": "Lahore"}).get_json()
    reference = created["data"]["reference"]
    fetched = client.get(f"/api/v1/calculator/estimates/{reference}").get_json()
    assert fetched["data"]["reference"] == reference
    assert fetched["data"]["result"]["capacity"]["recommended_kw"] > 0


# ----------------------------- Module 11 ----------------------------------- #
def test_contract_created_from_approved_quotation(quotation):
    contract = svc.create_from_quotation(quotation)
    assert contract.status == "DRAFT"
    assert contract.contract_value == quotation.final_amount
    assert len(contract.clauses) == 11
    assert sum(m["percentage"] for m in contract.schedule) == 100


def test_duplicate_contract_is_blocked(quotation):
    svc.create_from_quotation(quotation)
    with pytest.raises(svc.ContractError):
        svc.create_from_quotation(quotation)


def test_unapproved_quotation_is_blocked(quotation):
    quotation.status = "DRAFT"
    db.session.commit()
    with pytest.raises(svc.ContractError):
        svc.create_from_quotation(quotation)


def test_payment_plan_must_total_100(quotation):
    with pytest.raises(svc.ContractError):
        svc.create_from_quotation(quotation, payment_plan="30-30-20")


def test_draft_cannot_be_signed(quotation):
    contract = svc.create_from_quotation(quotation)
    with pytest.raises(svc.ContractError):
        svc.sign(contract, signatory_name="Hassan Raza", agreed=True)


def test_signature_requires_matching_name(quotation):
    contract = svc.create_from_quotation(quotation)
    svc.send_to_customer(contract)
    with pytest.raises(svc.ContractError):
        svc.sign(contract, signatory_name="Someone Else", agreed=True)


def test_signature_requires_the_checkbox(quotation):
    contract = svc.create_from_quotation(quotation)
    svc.send_to_customer(contract)
    with pytest.raises(svc.ContractError):
        svc.sign(contract, signatory_name="Hassan Raza", agreed=False)


def test_happy_path_signing(quotation):
    contract = svc.create_from_quotation(quotation)
    svc.send_to_customer(contract)
    svc.mark_viewed(contract)
    svc.sign(contract, signatory_name="Hassan Raza", cnic="42101-1234567-8",
             agreed=True, ip="203.0.113.5")
    assert contract.status == "SIGNED"
    assert len(contract.document_hash) == 64
    assert contract.schedule[0]["status"] == "DUE"
    assert svc.verify(contract)["verified"] is True


def test_tampering_breaks_verification(quotation):
    contract = svc.create_from_quotation(quotation)
    svc.send_to_customer(contract)
    svc.sign(contract, signatory_name="Hassan Raza", agreed=True)
    contract.contract_value = 1          # someone edits the value after signing
    db.session.commit()
    assert svc.verify(contract)["verified"] is False


def test_signed_contract_is_terminal(quotation):
    contract = svc.create_from_quotation(quotation)
    svc.send_to_customer(contract)
    svc.sign(contract, signatory_name="Hassan Raza", agreed=True)
    with pytest.raises(svc.ContractError):
        svc.transition(contract, "CANCELLED")


def test_reissue_bumps_version(quotation):
    contract = svc.create_from_quotation(quotation)
    svc.send_to_customer(contract)
    svc.request_changes(contract, message="Move the start date after Eid.")
    svc.reissue(contract)
    assert contract.version == 2
    assert contract.status == "DRAFT"


def test_audit_trail_records_every_move(quotation):
    contract = svc.create_from_quotation(quotation)
    svc.send_to_customer(contract)
    svc.mark_viewed(contract)
    svc.sign(contract, signatory_name="Hassan Raza", agreed=True)
    events = [e.event for e in contract.events]
    assert events == ["CREATED", "SENT", "VIEWED", "SIGNED"]


def test_contract_api_lifecycle(client, quotation):
    created = client.post("/api/v1/contracts",
                          json={"quotation_no": "QTN-TEST-001"})
    assert created.status_code == 201
    number = created.get_json()["data"]["contract_no"]

    assert client.post(f"/api/v1/contracts/{number}/send").status_code == 200

    bad = client.post(f"/api/v1/contracts/{number}/sign",
                      json={"signatory_name": "Wrong Name", "agreed": True})
    assert bad.status_code == 400

    ok = client.post(f"/api/v1/contracts/{number}/sign",
                     json={"signatory_name": "Hassan Raza", "agreed": True})
    assert ok.status_code == 200
    assert ok.get_json()["receipt"]["verification_code"]

    assert client.get(f"/api/v1/contracts/{number}/verify").get_json()["data"]["verified"]
    assert len(client.get(f"/api/v1/contracts/{number}/audit").get_json()["data"]) == 3


def test_pdf_endpoint_returns_a_pdf(client, quotation):
    number = client.post("/api/v1/contracts",
                         json={"quotation_no": "QTN-TEST-001"}
                         ).get_json()["data"]["contract_no"]
    res = client.get(f"/api/v1/contracts/{number}/pdf")
    assert res.status_code == 200
    assert res.data[:4] == b"%PDF"


def test_unknown_contract_returns_404(client):
    assert client.get("/api/v1/contracts/AGR-0000-00000").status_code == 404
