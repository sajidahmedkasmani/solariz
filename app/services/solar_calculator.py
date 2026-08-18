"""
Module 5 — Rule-Based Solar Calculation.

Pure functions, no Flask imports, no database. Everything here is deterministic
engineering arithmetic, which makes it trivially unit-testable and keeps the
blueprint layer thin.

Pipeline
--------
    consumption -> capacity -> derating -> standard size -> panels
                                                        -> inverter
                                                        -> battery
                                                        -> roof check
                                                        -> cost & payback
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

from .reference_data import (
    PEAK_SUN_HOURS, APPLIANCES, PANELS, INVERTER_SIZES, STANDARD_SYSTEM_SIZES,
    BATTERY_UNIT, COST_PER_KW, SYSTEM_TYPES, TARIFF_SLABS, NET_METERING_BUYBACK,
    PACKAGES,
)

# Engineering constants (mirrored in config.py so ops can override them).
SYSTEM_LOSS_FACTOR = 0.20
PERFORMANCE_RATIO = 0.78
BATTERY_DOD = 0.80
BATTERY_ROUNDTRIP_EFF = 0.90
PANEL_SPACING_FACTOR = 1.25
GRID_EMISSION_FACTOR = 0.50


class CalculationError(ValueError):
    """Raised when the submitted requirement cannot be sized."""


# --------------------------------------------------------------------------- #
# Input container
# --------------------------------------------------------------------------- #
@dataclass
class SolarInput:
    monthly_units: float = 0.0
    monthly_bill: float = 0.0
    city: str = "Karachi"
    property_type: str = "Residential"
    system_type: str = "hybrid"
    roof_area_sqft: float = 0.0
    backup_hours: float = 0.0
    budget: float = 0.0
    panel_code: str = "JA-550M"
    appliances: dict = field(default_factory=dict)   # {"fan": 6, "led_light": 12}

    @classmethod
    def from_payload(cls, data: dict) -> "SolarInput":
        def num(key, default=0.0):
            raw = data.get(key, default)
            if raw in (None, "", []):
                return default
            try:
                return float(raw)
            except (TypeError, ValueError):
                raise CalculationError(f"'{key}' must be a number, got {raw!r}")

        appliances = data.get("appliances") or {}
        if not isinstance(appliances, dict):
            raise CalculationError("'appliances' must be an object of {code: quantity}")
        cleaned = {}
        for code, qty in appliances.items():
            if code not in APPLIANCES:
                raise CalculationError(f"Unknown appliance '{code}'")
            try:
                q = int(qty)
            except (TypeError, ValueError):
                raise CalculationError(f"Quantity for '{code}' must be a whole number")
            if q > 0:
                cleaned[code] = q

        system_type = (data.get("system_type") or "hybrid").lower()
        if system_type not in SYSTEM_TYPES:
            raise CalculationError(f"Unknown system type '{system_type}'")

        return cls(
            monthly_units=num("monthly_units"),
            monthly_bill=num("monthly_bill"),
            city=data.get("city") or "Karachi",
            property_type=data.get("property_type") or "Residential",
            system_type=system_type,
            roof_area_sqft=num("roof_area_sqft"),
            backup_hours=num("backup_hours"),
            budget=num("budget"),
            panel_code=data.get("panel_code") or "JA-550M",
            appliances=cleaned,
        )

    def validate(self):
        if self.monthly_units <= 0 and not self.appliances and self.monthly_bill <= 0:
            raise CalculationError(
                "Enter your monthly units, your monthly bill, or pick your appliances "
                "so the system has something to size against."
            )
        if self.monthly_units < 0 or self.monthly_bill < 0:
            raise CalculationError("Consumption and bill cannot be negative.")
        if self.backup_hours < 0 or self.backup_hours > 24:
            raise CalculationError("Backup hours must be between 0 and 24.")
        if self.roof_area_sqft < 0:
            raise CalculationError("Roof area cannot be negative.")


# --------------------------------------------------------------------------- #
# Individual rules — each one is independently testable
# --------------------------------------------------------------------------- #
def peak_sun_hours(city: str) -> float:
    return PEAK_SUN_HOURS.get(city, PEAK_SUN_HOURS["Other"])


def units_from_bill(bill: float) -> float:
    """Reverse the slab tariff to approximate units when the customer only
    remembers the rupee amount on the bill."""
    if bill <= 0:
        return 0.0
    remaining, units, previous_cap = bill, 0.0, 0
    for cap, rate in TARIFF_SLABS:
        slab_units = cap - previous_cap
        slab_cost = slab_units * rate
        if remaining <= slab_cost:
            return round(units + remaining / rate, 1)
        remaining -= slab_cost
        units += slab_units
        previous_cap = cap
    return round(units, 1)


def bill_from_units(units: float) -> float:
    """Forward slab tariff — used for the savings model."""
    if units <= 0:
        return 0.0
    cost, previous_cap, left = 0.0, 0, units
    for cap, rate in TARIFF_SLABS:
        slab_units = min(left, cap - previous_cap)
        cost += slab_units * rate
        left -= slab_units
        previous_cap = cap
        if left <= 0:
            break
    return round(cost, 0)


def appliance_load(selection: dict) -> dict:
    """Connected load, surge load and daily energy from the appliance list."""
    rows, connected, surge, daily_kwh = [], 0.0, 0.0, 0.0
    for code, qty in selection.items():
        spec = APPLIANCES[code]
        watts = spec["watts"] * qty
        rows.append({
            "code": code, "label": spec["label"], "quantity": qty,
            "unit_watts": spec["watts"], "total_watts": watts,
            "daily_hours": spec["hours"],
            "daily_kwh": round(watts * spec["hours"] / 1000, 2),
        })
        connected += watts
        surge += watts * spec["surge"]
        daily_kwh += watts * spec["hours"] / 1000
    rows.sort(key=lambda r: r["total_watts"], reverse=True)
    return {
        "items": rows,
        "connected_load_w": round(connected),
        "surge_load_w": round(surge),
        "daily_kwh": round(daily_kwh, 2),
        "monthly_units": round(daily_kwh * 30, 1),
    }


def required_capacity(daily_kwh: float, psh: float) -> float:
    if psh <= 0:
        raise CalculationError("Peak sun hours must be greater than zero.")
    return round(daily_kwh / psh, 2)


def apply_losses(capacity_kw: float, loss: float = SYSTEM_LOSS_FACTOR) -> float:
    return round(capacity_kw * (1 + loss), 2)


def snap_to_standard(capacity_kw: float) -> float:
    for size in STANDARD_SYSTEM_SIZES:
        if size >= capacity_kw:
            return float(size)
    return float(math.ceil(capacity_kw / 10) * 10)


def panel_count(system_kw: float, panel_watts: int) -> int:
    return math.ceil(system_kw * 1000 / panel_watts)


def inverter_size(system_kw: float, system_type: str) -> float:
    """On-grid inverters are deliberately undersized ~1.2x DC/AC ratio.
    Hybrid and off-grid match array size so they can also carry the load."""
    target = system_kw / 1.2 if system_type == "on_grid" else system_kw
    for size in INVERTER_SIZES:
        if size >= target:
            return float(size)
    return float(math.ceil(target / 5) * 5)


def battery_bank(backup_load_w: float, backup_hours: float) -> dict:
    """Battery Capacity = Backup Load x Backup Hours, then corrected for
    depth-of-discharge and round-trip efficiency."""
    if backup_hours <= 0 or backup_load_w <= 0:
        return {"required_kwh": 0, "usable_kwh": 0, "units": 0,
                "unit": None, "installed_kwh": 0, "cost": 0}
    raw_kwh = backup_load_w * backup_hours / 1000
    corrected = raw_kwh / (BATTERY_DOD * BATTERY_ROUNDTRIP_EFF)
    units = math.ceil(corrected / BATTERY_UNIT["kwh"])
    return {
        "required_kwh": round(raw_kwh, 2),
        "usable_kwh": round(corrected, 2),
        "units": units,
        "unit": BATTERY_UNIT,
        "installed_kwh": round(units * BATTERY_UNIT["kwh"], 2),
        "cost": units * BATTERY_UNIT["price"],
    }


def roof_check(panels: int, panel_area: float, available_sqft: float) -> dict:
    needed_sqm = panels * panel_area * PANEL_SPACING_FACTOR
    needed_sqft = needed_sqm * 10.7639
    fits = available_sqft <= 0 or available_sqft >= needed_sqft
    return {
        "panels": panels,
        "required_sqm": round(needed_sqm, 1),
        "required_sqft": round(needed_sqft),
        "available_sqft": round(available_sqft),
        "fits": fits,
        "shortfall_sqft": 0 if fits else round(needed_sqft - available_sqft),
        "max_panels_on_roof": (
            int(available_sqft / 10.7639 / (panel_area * PANEL_SPACING_FACTOR))
            if available_sqft > 0 else None
        ),
        "checked": available_sqft > 0,
    }


def generation_forecast(system_kw: float, psh: float) -> dict:
    daily = system_kw * psh * PERFORMANCE_RATIO
    return {
        "daily_kwh": round(daily, 1),
        "monthly_kwh": round(daily * 30, 1),
        "annual_kwh": round(daily * 365, 1),
        "performance_ratio": PERFORMANCE_RATIO,
    }


def financials(system_kw: float, system_type: str, battery_cost: float,
               monthly_units: float, generation: dict) -> dict:
    equipment = system_kw * COST_PER_KW[system_type]
    total = equipment + battery_cost
    generated = generation["monthly_kwh"]
    offset = min(generated, monthly_units)
    exported = max(0.0, generated - monthly_units)

    bill_now = bill_from_units(monthly_units)
    bill_after = bill_from_units(max(0.0, monthly_units - offset))
    export_credit = exported * NET_METERING_BUYBACK if SYSTEM_TYPES[system_type]["net_metering"] else 0
    monthly_saving = bill_now - bill_after + export_credit
    annual_saving = monthly_saving * 12
    payback_years = round(total / annual_saving, 1) if annual_saving > 0 else None

    return {
        "estimated_cost": round(total),
        "equipment_and_installation": round(equipment),
        "battery_cost": round(battery_cost),
        "cost_per_kw": COST_PER_KW[system_type],
        "current_monthly_bill": round(bill_now),
        "projected_monthly_bill": round(bill_after),
        "units_offset": round(offset, 1),
        "units_exported": round(exported, 1),
        "export_credit": round(export_credit),
        "monthly_saving": round(monthly_saving),
        "annual_saving": round(annual_saving),
        "payback_years": payback_years,
        "twenty_five_year_saving": round(annual_saving * 25 - total),
        "co2_offset_tonnes_year": round(generation["annual_kwh"] * GRID_EMISSION_FACTOR / 1000, 2),
        "trees_equivalent": round(generation["annual_kwh"] * GRID_EMISSION_FACTOR / 21),
    }


def match_packages(system_kw: float, system_type: str, limit: int = 3) -> list:
    scored = []
    for pkg in PACKAGES:
        size_gap = abs(pkg["size"] - system_kw)
        type_penalty = 0 if pkg["type"] == system_type else 6
        scored.append((size_gap + type_penalty, pkg))
    scored.sort(key=lambda row: row[0])
    out = []
    for gap, pkg in scored[:limit]:
        item = dict(pkg)
        item["fit"] = "Best match" if gap < 1 else ("Close fit" if gap <= 3 else "Alternative")
        item["type_label"] = SYSTEM_TYPES[pkg["type"]]["label"]
        out.append(item)
    return out


def build_notes(inp: SolarInput, result: dict) -> list:
    """Human-readable advisory flags — the part customers actually read."""
    notes = []
    roof = result["roof"]
    fin = result["financials"]

    if not roof["fits"] and roof["checked"]:
        notes.append({
            "level": "warning",
            "text": (f"Your roof is about {roof['shortfall_sqft']:,} sq ft short for "
                     f"{roof['panels']} panels. A site survey can confirm whether an "
                     f"elevated structure or higher-wattage panels will close the gap."),
        })
    elif roof["checked"]:
        notes.append({"level": "ok",
                      "text": f"Your {roof['available_sqft']:,} sq ft roof comfortably holds "
                              f"{roof['panels']} panels ({roof['required_sqft']:,} sq ft needed)."})

    if inp.budget > 0:
        if fin["estimated_cost"] > inp.budget:
            over = int(fin["estimated_cost"] - inp.budget)
            notes.append({"level": "warning",
                          "text": f"This system is PKR {over:,} above your budget. Ask your sales "
                                  f"representative about the 30/50/20 instalment plan or a smaller "
                                  f"first phase."})
        else:
            notes.append({"level": "ok",
                          "text": f"The estimate lands inside your PKR {int(inp.budget):,} budget."})

    if inp.system_type == "on_grid" and inp.backup_hours > 0:
        notes.append({"level": "info",
                      "text": "On-grid systems shut down during a power cut for lineman safety. "
                              "You asked for backup, so a hybrid system is the closer match."})

    if inp.system_type == "off_grid" and result["battery"]["units"] == 0:
        notes.append({"level": "warning",
                      "text": "An off-grid system needs storage. Set your required backup hours "
                              "so the battery bank can be sized."})

    if SYSTEM_TYPES[inp.system_type]["net_metering"] and fin["units_exported"] > 0:
        notes.append({"level": "info",
                      "text": f"You would export about {fin['units_exported']:,.0f} units a month. "
                              f"Net-metering approval is handled in the documentation module."})

    if result["capacity"]["recommended_kw"] > result["capacity"]["adjusted_kw"] + 1.5:
        notes.append({"level": "info",
                      "text": "Rounded up to the next standard inverter size, which leaves room "
                              "to add load later without replacing equipment."})
    return notes


# --------------------------------------------------------------------------- #
# Orchestrator
# --------------------------------------------------------------------------- #
def calculate(payload: dict) -> dict:
    inp = SolarInput.from_payload(payload)
    inp.validate()

    psh = peak_sun_hours(inp.city)
    loads = appliance_load(inp.appliances)

    # Consumption basis — prefer metered units, then bill, then appliance profile.
    if inp.monthly_units > 0:
        monthly_units, basis = inp.monthly_units, "Metered monthly units"
    elif inp.monthly_bill > 0:
        monthly_units, basis = units_from_bill(inp.monthly_bill), "Estimated from monthly bill"
    else:
        monthly_units, basis = loads["monthly_units"], "Derived from appliance list"

    daily_kwh = round(monthly_units / 30, 2)

    base_kw = required_capacity(daily_kwh, psh)
    adjusted_kw = apply_losses(base_kw)
    recommended_kw = snap_to_standard(adjusted_kw)

    panel = next((p for p in PANELS if p["code"] == inp.panel_code), PANELS[0])
    panels = panel_count(recommended_kw, panel["watts"])
    exact_panels = round(recommended_kw * 1000 / panel["watts"], 2)

    inverter_kw = inverter_size(recommended_kw, inp.system_type)

    # Backup load: appliance connected load if given, else 60% of average draw.
    backup_load_w = loads["connected_load_w"] or round(daily_kwh * 1000 / 24 * 1.6)
    battery = battery_bank(backup_load_w if SYSTEM_TYPES[inp.system_type]["batteries"] else 0,
                           inp.backup_hours)

    roof = roof_check(panels, panel["area"], inp.roof_area_sqft)
    generation = generation_forecast(recommended_kw, psh)
    fin = financials(recommended_kw, inp.system_type, battery["cost"], monthly_units, generation)

    result = {
        "input": asdict(inp),
        "basis": basis,
        "location": {"city": inp.city, "peak_sun_hours": psh},
        "consumption": {
            "monthly_units": round(monthly_units, 1),
            "daily_kwh": daily_kwh,
            "connected_load_w": loads["connected_load_w"],
            "surge_load_w": loads["surge_load_w"],
            "appliance_daily_kwh": loads["daily_kwh"],
            "appliances": loads["items"],
        },
        "capacity": {
            "base_kw": base_kw,
            "loss_factor": SYSTEM_LOSS_FACTOR,
            "adjusted_kw": adjusted_kw,
            "recommended_kw": recommended_kw,
        },
        "array": {
            "panel": panel,
            "exact_panels": exact_panels,
            "panel_count": panels,
            "array_watts": panels * panel["watts"],
            "panel_cost": panels * panel["price"],
        },
        "inverter": {
            "size_kw": inverter_kw,
            "type": SYSTEM_TYPES[inp.system_type]["label"],
            "dc_ac_ratio": round(recommended_kw / inverter_kw, 2) if inverter_kw else None,
        },
        "battery": battery,
        "roof": roof,
        "generation": generation,
        "financials": fin,
        "system_type": {"code": inp.system_type, **SYSTEM_TYPES[inp.system_type]},
        "packages": match_packages(recommended_kw, inp.system_type),
        "workings": [
            {"step": "Daily consumption",
             "formula": "Monthly units / 30",
             "substitution": f"{monthly_units:,.0f} / 30",
             "result": f"{daily_kwh} kWh per day"},
            {"step": "Base capacity",
             "formula": "Daily consumption / peak sun hours",
             "substitution": f"{daily_kwh} / {psh}",
             "result": f"{base_kw} kW"},
            {"step": "Loss correction",
             "formula": f"Base capacity x {1 + SYSTEM_LOSS_FACTOR}",
             "substitution": f"{base_kw} x {1 + SYSTEM_LOSS_FACTOR}",
             "result": f"{adjusted_kw} kW"},
            {"step": "Standard size",
             "formula": "Next standard inverter size at or above the corrected capacity",
             "substitution": f"ceil({adjusted_kw}) -> {recommended_kw:g} kW",
             "result": f"{recommended_kw:g} kW"},
            {"step": "Panel count",
             "formula": "System watts / panel wattage",
             "substitution": f"{int(recommended_kw * 1000):,} / {panel['watts']}",
             "result": f"{exact_panels} rounded up to {panels} panels"},
            {"step": "Battery bank",
             "formula": "Backup load x backup hours, corrected for depth of discharge",
             "substitution": (f"{backup_load_w:,} W x {inp.backup_hours:g} h / "
                              f"({BATTERY_DOD} x {BATTERY_ROUNDTRIP_EFF})"
                              if battery["units"] else "No backup requested"),
             "result": (f"{battery['installed_kwh']} kWh ({battery['units']} x "
                        f"{BATTERY_UNIT['kwh']} kWh)" if battery["units"] else "No battery"),},
        ],
    }
    result["notes"] = build_notes(inp, result)
    return result
