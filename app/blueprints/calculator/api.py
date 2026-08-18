"""
Module 5 REST API — /api/v1/calculator/*

Every response is {"ok": bool, ...}. Errors carry a plain-language "error"
string that the UI shows verbatim.
"""
import json

from flask import Blueprint, request, jsonify

from ...extensions import db
from ...models import SolarEstimate, Customer
from ...services import solar_calculator as calc
from ...services.reference_data import (
    PEAK_SUN_HOURS, APPLIANCES, PANELS, SYSTEM_TYPES, PACKAGES, PROPERTY_TYPES,
)

calculator_api = Blueprint("calculator_api", __name__, url_prefix="/api/v1/calculator")


def fail(message, status=400):
    return jsonify(ok=False, error=message), status


@calculator_api.errorhandler(calc.CalculationError)
def handle_calc_error(err):
    return fail(str(err), 422)


# --------------------------------------------------------------------------- #
@calculator_api.get("/reference")
def reference():
    """Everything the form needs to render: cities, appliances, panels, types."""
    return jsonify(ok=True, data={
        "cities": [{"name": c, "peak_sun_hours": h} for c, h in PEAK_SUN_HOURS.items()],
        "appliances": [{"code": k, **v} for k, v in APPLIANCES.items()],
        "panels": PANELS,
        "system_types": [{"code": k, **v} for k, v in SYSTEM_TYPES.items()],
        "property_types": PROPERTY_TYPES,
        "packages": PACKAGES,
        "constants": {
            "loss_factor": calc.SYSTEM_LOSS_FACTOR,
            "performance_ratio": calc.PERFORMANCE_RATIO,
            "battery_dod": calc.BATTERY_DOD,
        },
    })


@calculator_api.post("/appliance-load")
def appliance_load():
    """Live connected-load readout while the customer ticks appliances."""
    payload = request.get_json(silent=True) or {}
    selection = payload.get("appliances") or {}
    cleaned = {}
    for code, qty in selection.items():
        if code not in APPLIANCES:
            return fail(f"Unknown appliance '{code}'.", 422)
        try:
            q = int(qty)
        except (TypeError, ValueError):
            return fail(f"Quantity for '{code}' must be a whole number.", 422)
        if q > 0:
            cleaned[code] = q
    return jsonify(ok=True, data=calc.appliance_load(cleaned))


@calculator_api.post("/estimate")
def estimate():
    """Run the full sizing pipeline. Stateless — nothing is saved."""
    payload = request.get_json(silent=True)
    if payload is None:
        return fail("Send a JSON body.", 400)
    try:
        return jsonify(ok=True, data=calc.calculate(payload))
    except calc.CalculationError as err:
        return fail(str(err), 422)


@calculator_api.post("/estimates")
def save_estimate():
    """Persist a run so sales can pick it up as a lead."""
    payload = request.get_json(silent=True)
    if payload is None:
        return fail("Send a JSON body.", 400)
    try:
        result = calc.calculate(payload)
    except calc.CalculationError as err:
        return fail(str(err), 422)

    customer_id = payload.get("customer_id")
    if customer_id and not db.session.get(Customer, customer_id):
        return fail(f"No customer with id {customer_id}.", 404)

    est = SolarEstimate(
        reference=SolarEstimate.new_reference(),
        customer_id=customer_id,
        city=result["location"]["city"],
        property_type=result["input"]["property_type"],
        system_type=result["input"]["system_type"],
        monthly_units=result["consumption"]["monthly_units"],
        monthly_bill=result["input"]["monthly_bill"],
        roof_area_sqft=result["input"]["roof_area_sqft"],
        backup_hours=result["input"]["backup_hours"],
        budget=result["input"]["budget"],
        recommended_kw=result["capacity"]["recommended_kw"],
        panel_count=result["array"]["panel_count"],
        battery_kwh=result["battery"]["installed_kwh"],
        estimated_cost=result["financials"]["estimated_cost"],
        monthly_saving=result["financials"]["monthly_saving"],
        payback_years=result["financials"]["payback_years"],
        input_json=json.dumps(result["input"]),
        result_json=json.dumps(result),
    )
    db.session.add(est)
    db.session.commit()
    return jsonify(ok=True, data=est.to_dict()), 201


@calculator_api.get("/estimates")
def list_estimates():
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 20, type=int), 100)
    query = SolarEstimate.query.order_by(SolarEstimate.created_at.desc())
    if city := request.args.get("city"):
        query = query.filter(SolarEstimate.city == city)
    if stype := request.args.get("system_type"):
        query = query.filter(SolarEstimate.system_type == stype)
    pager = query.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(ok=True,
                   data=[e.to_dict() for e in pager.items],
                   meta={"page": pager.page, "pages": pager.pages,
                         "total": pager.total, "per_page": per_page})


@calculator_api.get("/estimates/<reference>")
def get_estimate(reference):
    est = SolarEstimate.query.filter_by(reference=reference).first()
    if not est:
        return fail(f"No estimate found with reference {reference}.", 404)
    return jsonify(ok=True, data={**est.to_dict(), "result": est.result})


@calculator_api.get("/packages")
def packages():
    """Package shortlist for a given size, e.g. ?kw=8&system_type=hybrid"""
    kw = request.args.get("kw", type=float)
    stype = request.args.get("system_type", "hybrid")
    if kw is None:
        return fail("Pass ?kw= with the system size in kilowatts.", 400)
    if stype not in SYSTEM_TYPES:
        return fail(f"Unknown system type '{stype}'.", 422)
    return jsonify(ok=True, data=calc.match_packages(kw, stype, limit=4))
