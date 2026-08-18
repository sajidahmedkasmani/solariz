"""
Module 11 — Contract and Approval System.

Builds an installation agreement from an approved quotation, drives it through
its lifecycle, and records digital acceptance with tamper-evident evidence.
"""
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, date, timedelta

from ..extensions import db
from ..models import Contract, ContractEvent, Quotation

VALIDITY_DAYS = 15
COOLING_OFF_DAYS = 7
COMPANY = {
    "name": "SolarEase Energy (Pvt) Ltd",
    "ntn": "NTN 4820193-6",
    "address": "Plot 42, Korangi Industrial Area, Karachi, Pakistan",
    "phone": "+92 21 3456 7890",
    "email": "contracts@solarease.pk",
}


class ContractError(Exception):
    """Business-rule violation. The API layer maps this to 409."""
    def __init__(self, message, code=409):
        super().__init__(message)
        self.code = code


# --------------------------------------------------------------------------- #
# Document assembly
# --------------------------------------------------------------------------- #
def build_payment_schedule(total: float, plan: str = "30-50-20") -> list:
    """Convert a plan string like '30-50-20' into dated milestones."""
    try:
        parts = [int(p) for p in plan.split("-")]
    except ValueError:
        raise ContractError("Payment plan must look like '30-50-20'.", 400)
    if sum(parts) != 100:
        raise ContractError(f"Payment percentages add up to {sum(parts)}%, not 100%.", 400)

    labels = [
        "Advance on signing", "Before installation starts", "On testing and handover",
        "Post-handover retention", "Final instalment",
    ]
    triggers = [
        "Contract signed", "Equipment dispatched to site",
        "System tested and handed over", "30 days after handover", "As agreed",
    ]
    schedule, running = [], 0
    for i, pct in enumerate(parts):
        amount = round(total * pct / 100)
        running += amount
        schedule.append({
            "milestone": i + 1,
            "label": labels[min(i, len(labels) - 1)],
            "trigger": triggers[min(i, len(triggers) - 1)],
            "percentage": pct,
            "amount": amount,
            "status": "PENDING",
        })
    # Absorb rounding drift into the last milestone.
    if schedule and running != round(total):
        schedule[-1]["amount"] += round(total) - running
    return schedule


def default_clauses(quotation: Quotation, installation_days: int) -> list:
    value = quotation.final_amount
    return [
        {"no": 1, "title": "Scope of work",
         "body": (f"{COMPANY['name']} will supply, install, test and hand over a "
                  f"{quotation.system_capacity_kw:g} kW {quotation.system_type.replace('_', '-')} "
                  f"solar power system at the address recorded in quotation "
                  f"{quotation.quotation_no}. The scope covers panels, inverter, mounting "
                  f"structure, DC and AC wiring, protection devices, earthing and commissioning.")},
        {"no": 2, "title": "Contract value",
         "body": (f"The total contract value is PKR {value:,.0f}, inclusive of applicable taxes "
                  f"as itemised in the quotation. Prices are held for the validity period of "
                  f"this agreement and are not subject to revision once signed.")},
        {"no": 3, "title": "Timeline",
         "body": (f"Installation will be completed within {installation_days} working days of the "
                  f"advance payment clearing, subject to site readiness and roof access being "
                  f"provided by the customer.")},
        {"no": 4, "title": "Payment schedule",
         "body": ("Payments fall due against the milestones listed in the schedule below. "
                  "Work on the next milestone begins only after the preceding payment is "
                  "verified by the finance officer.")},
        {"no": 5, "title": "Customer responsibilities",
         "body": ("The customer will provide safe roof access, a working electricity connection "
                  "for tools, a secure area for equipment storage, and any documents required "
                  "for the net-metering application.")},
        {"no": 6, "title": "Company responsibilities",
         "body": ("The company will use tier-1 equipment matching the agreed specification, "
                  "deploy certified technicians, follow the installation safety checklist, "
                  "and hand over all warranty certificates and test reports at completion.")},
        {"no": 7, "title": "Warranty",
         "body": ("Equipment carries the manufacturer warranties listed below. Installation "
                  "workmanship is warranted for 12 months from the handover date. Warranty "
                  "excludes damage from tampering, storm, fire or third-party modification.")},
        {"no": 8, "title": "Net metering",
         "body": ("Where the system is grid-tied, the company will prepare and submit the "
                  "net-metering application. Approval timelines are set by the distribution "
                  "company and are outside the company's control.")},
        {"no": 9, "title": "Cancellation",
         "body": (f"The customer may cancel within {COOLING_OFF_DAYS} days of signing for a full "
                  f"refund of the advance, less any documented mobilisation cost. After equipment "
                  f"is dispatched, the advance becomes non-refundable.")},
        {"no": 10, "title": "Dispute resolution",
         "body": ("Disputes will first be referred to the company's service manager. Unresolved "
                  "matters will be settled under the Arbitration Act 1940, seated in Karachi.")},
        {"no": 11, "title": "Electronic acceptance",
         "body": ("Acceptance recorded through the SolarEase platform, including the signatory "
                  "name, timestamp, IP address and document hash, constitutes a valid signature "
                  "under the Electronic Transactions Ordinance 2002.")},
    ]


def default_warranty(quotation: Quotation) -> list:
    rows = [
        {"component": "Solar panels", "term": "12 years product / 25 years performance",
         "covered_by": "Manufacturer"},
        {"component": "Inverter", "term": "5 years", "covered_by": "Manufacturer"},
        {"component": "Mounting structure", "term": "10 years against corrosion",
         "covered_by": "SolarEase"},
        {"component": "Installation workmanship", "term": "12 months", "covered_by": "SolarEase"},
    ]
    if quotation.system_type in ("hybrid", "off_grid"):
        rows.insert(2, {"component": "Lithium battery", "term": "3 years / 6000 cycles",
                        "covered_by": "Manufacturer"})
    return rows


def default_scope(quotation: Quotation) -> list:
    return [
        f"Supply of a {quotation.system_capacity_kw:g} kW "
        f"{quotation.system_type.replace('_', '-')} solar system",
        "Design drawings and single-line diagram",
        "Mounting structure fabrication and installation",
        "DC and AC wiring, protection devices and earthing",
        "System commissioning and performance testing",
        "Customer training on monitoring and safe shutdown",
        "Handover file: test report, warranty cards, as-built drawing",
    ]


# --------------------------------------------------------------------------- #
# Hashing and verification
# --------------------------------------------------------------------------- #
def canonical_document(contract: Contract) -> str:
    """Deterministic representation of everything a signature commits to.

    Milestone `status` is deliberately excluded: payments move through PENDING ->
    DUE -> PAID after signing, and that operational movement must not invalidate
    the signature. The commercial terms — amounts, percentages, triggers — stay in.
    """
    schedule = [{k: v for k, v in m.items() if k != "status"} for m in contract.schedule]
    payload = {
        "contract_no": contract.contract_no,
        "version": contract.version,
        "quotation_no": contract.quotation.quotation_no if contract.quotation else None,
        "customer": contract.customer.full_name if contract.customer else None,
        "capacity_kw": contract.system_capacity_kw,
        "system_type": contract.system_type,
        "value": contract.contract_value,
        "installation_days": contract.installation_days,
        "scope": contract.scope,
        "equipment": contract.equipment,
        "schedule": schedule,
        "clauses": contract.clauses,
        "warranty": contract.warranty,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def document_hash(contract: Contract) -> str:
    return hashlib.sha256(canonical_document(contract).encode("utf-8")).hexdigest()


def verify(contract: Contract) -> dict:
    """Recompute the hash and compare it with the one stored at signing time."""
    if contract.status != "SIGNED":
        return {"verified": False, "reason": "Contract is not signed."}
    current = document_hash(contract)
    return {
        "verified": current == contract.document_hash,
        "stored_hash": contract.document_hash,
        "current_hash": current,
        "signatory": contract.signatory_name,
        "signed_at": contract.signed_at.isoformat() if contract.signed_at else None,
        "verification_code": contract.verification_code,
        "reason": None if current == contract.document_hash
                  else "Document content changed after signing.",
    }


# --------------------------------------------------------------------------- #
# Lifecycle
# --------------------------------------------------------------------------- #
def log(contract: Contract, event: str, actor: str = "system",
        detail: str = None, ip: str = None):
    db.session.add(ContractEvent(contract=contract, event=event, actor=actor,
                                 detail=detail, ip_address=ip))


def create_from_quotation(quotation: Quotation, *, payment_plan="30-50-20",
                          installation_days=21, start_date=None,
                          actor="system", ip=None) -> Contract:
    if quotation.status.upper() != "APPROVED":
        raise ContractError(
            f"Quotation {quotation.quotation_no} is {quotation.status}. "
            f"Only an approved quotation can become a contract."
        )
    live = Contract.query.filter(
        Contract.quotation_id == quotation.id,
        Contract.status.notin_(["CANCELLED", "DECLINED", "EXPIRED"]),
    ).first()
    if live:
        raise ContractError(
            f"Contract {live.contract_no} already exists for this quotation "
            f"({live.status})."
        )

    value = quotation.final_amount
    contract = Contract(
        contract_no=Contract.new_number(),
        quotation_id=quotation.id,
        customer_id=quotation.customer_id,
        status="DRAFT",
        system_capacity_kw=quotation.system_capacity_kw,
        system_type=quotation.system_type,
        contract_value=value,
        installation_days=installation_days,
        start_date=start_date or (date.today() + timedelta(days=7)),
        expiry_date=date.today() + timedelta(days=VALIDITY_DAYS),
        scope_json=json.dumps(default_scope(quotation)),
        equipment_json=json.dumps(quotation.line_items),
        schedule_json=json.dumps(build_payment_schedule(value, payment_plan)),
        clauses_json=json.dumps(default_clauses(quotation, installation_days)),
        warranty_json=json.dumps(default_warranty(quotation)),
    )
    db.session.add(contract)
    db.session.flush()
    log(contract, "CREATED", actor,
        f"Drafted from quotation {quotation.quotation_no} • PKR {value:,.0f}", ip)
    db.session.commit()
    return contract


def transition(contract: Contract, new_status: str, *, actor="system",
               detail=None, ip=None) -> Contract:
    if contract.is_expired and new_status not in ("EXPIRED", "DRAFT", "CANCELLED"):
        raise ContractError(f"Contract {contract.contract_no} expired on "
                            f"{contract.expiry_date}. Reissue it to continue.")
    if not contract.can_move_to(new_status):
        raise ContractError(
            f"Cannot move a {contract.status} contract to {new_status}."
        )
    old = contract.status
    contract.status = new_status
    log(contract, new_status, actor, detail or f"{old} -> {new_status}", ip)
    db.session.commit()
    return contract


def send_to_customer(contract, *, actor="sales", ip=None):
    contract.expiry_date = date.today() + timedelta(days=VALIDITY_DAYS)
    return transition(contract, "SENT", actor=actor,
                      detail=f"Sent for signature, valid until {contract.expiry_date}", ip=ip)


def mark_viewed(contract, *, actor="customer", ip=None):
    if contract.status == "SENT":
        transition(contract, "VIEWED", actor=actor, detail="Opened by customer", ip=ip)
    return contract


def sign(contract: Contract, *, signatory_name: str, cnic: str = None,
         agreed: bool = False, ip=None, user_agent=None) -> Contract:
    if not contract.is_signable:
        if contract.is_expired:
            raise ContractError("This agreement has expired. Ask your sales "
                                "representative to reissue it.")
        raise ContractError(f"A {contract.status} contract cannot be signed.")
    if not agreed:
        raise ContractError("Tick the agreement box before signing.", 400)

    name = (signatory_name or "").strip()
    if len(name) < 3:
        raise ContractError("Enter your full name exactly as on your CNIC.", 400)
    expected = (contract.customer.full_name or "").strip().lower()
    if expected and name.lower() != expected:
        raise ContractError(
            f"The typed name must match the customer on record ({contract.customer.full_name}).",
            400,
        )

    contract.status = "SIGNED"
    contract.signed_at = datetime.utcnow()
    contract.signatory_name = name
    contract.signatory_cnic = cnic
    contract.signatory_ip = ip
    contract.signatory_agent = (user_agent or "")[:255]
    contract.document_hash = document_hash(contract)
    contract.verification_code = secrets.token_hex(4).upper()

    # Advance milestone 1 to DUE now that the trigger has fired.
    schedule = contract.schedule
    if schedule:
        schedule[0]["status"] = "DUE"
        contract.schedule_json = json.dumps(schedule)

    log(contract, "SIGNED", name,
        f"Digitally accepted • hash {contract.document_hash[:16]}… • "
        f"code {contract.verification_code}", ip)
    db.session.commit()
    return contract


def decline(contract, *, reason: str, actor="customer", ip=None):
    if not reason or len(reason.strip()) < 5:
        raise ContractError("Tell us briefly why you are declining.", 400)
    contract.decline_reason = reason.strip()
    return transition(contract, "DECLINED", actor=actor, detail=reason.strip(), ip=ip)


def request_changes(contract, *, message: str, actor="customer", ip=None):
    if not message or len(message.strip()) < 5:
        raise ContractError("Describe the change you need.", 400)
    contract.change_request = message.strip()
    return transition(contract, "CHANGES_REQUESTED", actor=actor,
                      detail=message.strip(), ip=ip)


def reissue(contract, *, actor="sales", ip=None):
    """Bump the version and return to DRAFT so sales can amend and resend."""
    if contract.status not in ("CHANGES_REQUESTED", "DECLINED", "EXPIRED"):
        raise ContractError(f"A {contract.status} contract cannot be reissued.")
    contract.version += 1
    contract.expiry_date = date.today() + timedelta(days=VALIDITY_DAYS)
    return transition(contract, "DRAFT", actor=actor,
                      detail=f"Reissued as version {contract.version}", ip=ip)


def expire_overdue():
    """Housekeeping job — call from Celery beat or a cron entry."""
    due = Contract.query.filter(
        Contract.expiry_date < date.today(),
        Contract.status.in_(["SENT", "VIEWED"]),
    ).all()
    for contract in due:
        contract.status = "EXPIRED"
        log(contract, "EXPIRED", "system", "Validity period elapsed")
    db.session.commit()
    return len(due)
