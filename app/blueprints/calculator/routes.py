"""Module 5 page routes."""
from flask import render_template, request, redirect, url_for, flash, abort

from . import calculator_bp
from ...models import SolarEstimate
from ...services import solar_calculator as calc
from ...services.reference_data import (
    PEAK_SUN_HOURS, APPLIANCES, PANELS, SYSTEM_TYPES, PROPERTY_TYPES,
)


@calculator_bp.get("/")
def index():
    """The customer-facing solar requirement form."""
    return render_template(
        "calculator/index.html",
        cities=sorted(PEAK_SUN_HOURS.keys()),
        peak_sun_hours=PEAK_SUN_HOURS,
        appliances=APPLIANCES,
        panels=PANELS,
        system_types=SYSTEM_TYPES,
        property_types=PROPERTY_TYPES,
    )


@calculator_bp.get("/estimates")
def estimate_list():
    page = request.args.get("page", 1, type=int)
    pager = (SolarEstimate.query
             .order_by(SolarEstimate.created_at.desc())
             .paginate(page=page, per_page=15, error_out=False))
    return render_template("calculator/estimates.html", pager=pager)


@calculator_bp.get("/estimates/<reference>")
def estimate_detail(reference):
    est = SolarEstimate.query.filter_by(reference=reference).first()
    if not est:
        abort(404)
    return render_template("calculator/estimate_detail.html", est=est, r=est.result)
