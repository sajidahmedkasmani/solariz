                                    
from datetime import datetime
import json

from flask import render_template, request, flash, redirect, url_for

from ...extensions import db
from ...models import Customer, SolarRequirement, SolarEstimate
from ...services import solar_calculator as calc
from ...services.reference_data import (
    APPLIANCES,
    PANELS,
    PEAK_SUN_HOURS,
    PROPERTY_TYPES,
    SYSTEM_TYPES,
)
from . import customer_requirements_bp


BUDGET_RANGES = {
    "Under 500,000": 500_000,
    "500,000 - 1,000,000": 1_000_000,
    "1,000,000 - 2,000,000": 2_000_000,
    "Above 2,000,000": 2_000_000,
}


def _page_context():
    return {
        "cities": sorted(PEAK_SUN_HOURS.keys()),
        "peak_sun_hours": PEAK_SUN_HOURS,
        "appliances": APPLIANCES,
        "panels": PANELS,
        "system_types": SYSTEM_TYPES,
        "property_types": PROPERTY_TYPES,
        "budget_ranges": BUDGET_RANGES,
    }


def _render_form():
    return render_template("customer_requirements/index.html", **_page_context())


@customer_requirements_bp.route("/", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return _render_form()

    # ----------------------------- customer / property -------------------
    full_name = request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    address = request.form.get("address", "").strip()
    city = request.form.get("city", "").strip()
    property_type = request.form.get("property_type", "").strip()

    # ----------------------------- calculator inputs ----------------------
    monthly_units = request.form.get("monthly_units", type=float)
    monthly_bill = request.form.get("monthly_bill", type=float)
    roof_area = request.form.get("roof_area_sqft", type=float)
    floors = request.form.get("floors", type=int)
    backup_hours = request.form.get("backup_hours", type=float)
    system_type = request.form.get("system_type", "hybrid").strip().lower()
    panel_code = request.form.get("panel_code", "JA-550M").strip()

    # ----------------------------- module 4 fields -----------------------
    installation_type = request.form.get("installation_type", "").strip()
    budget_range = request.form.get("budget_range", "").strip()
    preferred_date = request.form.get("preferred_date", "").strip()
    connection_type = request.form.get("connection_type", "").strip()

    required_fields = {
        "Full name": full_name,
        "Phone number": phone,
        "Email": email,
        "Property address": address,
        "City": city,
        "Property type": property_type,
        "Installation type": installation_type,
        "Budget range": budget_range,
        "Preferred installation date": preferred_date,
        "Current electricity connection type": connection_type,
    }

    for label, value in required_fields.items():
        if not value:
            flash(f"{label} is required.", "error")
            return _render_form()

    if monthly_units is None or monthly_units <= 0:
        flash("Monthly electricity units must be greater than 0.", "error")
        return _render_form()

    if monthly_bill is None or monthly_bill < 0:
        flash("Average monthly bill cannot be negative.", "error")
        return _render_form()

    if roof_area is None or roof_area <= 0:
        flash("Available roof area must be greater than 0.", "error")
        return _render_form()

    if floors is None or floors <= 0:
        flash("Number of floors must be at least 1.", "error")
        return _render_form()

    if backup_hours is None or backup_hours < 0 or backup_hours > 24:
        flash("Backup hours must be between 0 and 24.", "error")
        return _render_form()

    if city not in PEAK_SUN_HOURS:
        flash("Please select a valid city.", "error")
        return _render_form()

    if property_type not in PROPERTY_TYPES:
        flash("Please select a valid property type.", "error")
        return _render_form()

    if system_type not in SYSTEM_TYPES:
        flash("Please select a valid system type.", "error")
        return _render_form()

    if budget_range not in BUDGET_RANGES:
        flash("Please select a valid budget range.", "error")
        return _render_form()

    try:
        installation_date = datetime.strptime(preferred_date, "%Y-%m-%d").date()
    except ValueError:
        flash("Invalid preferred installation date.", "error")
        return _render_form()

    # ----------------------------- appliances -----------------------------
    appliances = {}
    for code in APPLIANCES:
        quantity = request.form.get(code, type=int)
        if quantity is None:
            quantity = 0
        if quantity < 0:
            flash(f"{APPLIANCES[code]['label']} quantity cannot be negative.", "error")
            return _render_form()
        if quantity > 0:
            appliances[code] = quantity

    # ----------------------------- calculate + save ----------------------
    payload = {
        "city": city,
        "property_type": property_type,
        "system_type": system_type,
        "monthly_units": monthly_units,
        "monthly_bill": monthly_bill,
        "roof_area_sqft": roof_area,
        "backup_hours": backup_hours,
        "budget": BUDGET_RANGES[budget_range],
        "panel_code": panel_code,
        "appliances": appliances,
    }

    try:
        # Use Module 5's existing calculation engine. Module 4 does not
        # duplicate any solar-sizing arithmetic.
        result = calc.calculate(payload)

        customer = Customer.query.filter_by(email=email).first()
        if customer:
            customer.full_name = full_name
            customer.phone = phone
            customer.city = city
            customer.address = address
            customer.property_type = property_type
        else:
            customer = Customer(
                full_name=full_name,
                email=email,
                phone=phone,
                city=city,
                address=address,
                property_type=property_type,
            )
            db.session.add(customer)
            db.session.flush()

        requirement = SolarRequirement(
            customer_id=customer.id,
            floors=floors,
            roof_area_sqft=roof_area,
            monthly_units=monthly_units,
            monthly_bill=monthly_bill,
            backup_hours=backup_hours,
            installation_type=installation_type,
            budget_range=budget_range,
            preferred_date=installation_date,
            connection_type=connection_type,
            ac=appliances.get("air_conditioner", 0),
            fans=appliances.get("fan", 0),
            lights=appliances.get("led_light", 0),
            tv=appliances.get("television", 0),
            refrigerator=appliances.get("refrigerator", 0),
            water_pump=appliances.get("water_pump", 0),
            computer=appliances.get("computer", 0),
            washing_machine=appliances.get("washing_machine", 0),
        )
        db.session.add(requirement)
        db.session.flush()

        # Keep a saved Module 5 estimate linked to the Module 4 customer.
        estimate = SolarEstimate(
            reference=SolarEstimate.new_reference(),
            customer_id=customer.id,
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
        db.session.add(estimate)
        db.session.commit()

        # The customer goes straight to the final estimate — no manual URL.
        return redirect(url_for("calculator.estimate_detail", reference=estimate.reference))

    except calc.CalculationError as err:
        db.session.rollback()
        flash(str(err), "error")
        return _render_form()

    except Exception:
        db.session.rollback()
        flash("Unable to save your requirement. Please try again.", "error")
        return _render_form()
