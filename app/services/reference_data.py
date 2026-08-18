"""
Module 5 reference data.

Everything the rule engine needs to size a system. Kept as plain dicts so it can
later be moved into `solar_system_types`, `products` and `solar_packages` tables
without changing the calculator's interface.
"""

# Annual average peak sun hours (PSH) by city — NREL/NASA-SSE derived.
PEAK_SUN_HOURS = {
    "Karachi": 5.3, "Hyderabad": 5.4, "Sukkur": 5.5, "Quetta": 5.6,
    "Multan": 5.2, "Bahawalpur": 5.3, "Faisalabad": 5.0, "Lahore": 4.9,
    "Gujranwala": 4.8, "Sialkot": 4.7, "Islamabad": 4.7, "Rawalpindi": 4.7,
    "Peshawar": 4.8, "Abbottabad": 4.5, "Gilgit": 4.6, "Other": 5.0,
}

# Appliance catalog: running watts, surge multiplier, typical daily run hours.
APPLIANCES = {
    "fan":              {"label": "Ceiling fan",      "watts": 75,   "surge": 1.5, "hours": 10},
    "led_light":        {"label": "LED light",        "watts": 12,   "surge": 1.0, "hours": 6},
    "air_conditioner":  {"label": "Air conditioner (1.5 ton inverter)", "watts": 1200, "surge": 2.0, "hours": 6},
    "refrigerator":     {"label": "Refrigerator",     "watts": 200,  "surge": 3.0, "hours": 8},
    "deep_freezer":     {"label": "Deep freezer",     "watts": 250,  "surge": 3.0, "hours": 8},
    "television":       {"label": "LED television",   "watts": 90,   "surge": 1.2, "hours": 5},
    "water_pump":       {"label": "Water pump (1 HP)", "watts": 750,  "surge": 3.0, "hours": 1},
    "computer":         {"label": "Computer / laptop", "watts": 150,  "surge": 1.2, "hours": 6},
    "washing_machine":  {"label": "Washing machine",  "watts": 500,  "surge": 2.0, "hours": 1},
    "iron":             {"label": "Electric iron",    "watts": 1000, "surge": 1.0, "hours": 0.5},
    "microwave":        {"label": "Microwave oven",   "watts": 1200, "surge": 1.5, "hours": 0.5},
    "water_dispenser":  {"label": "Water dispenser",  "watts": 550,  "surge": 1.5, "hours": 3},
    "motor_3hp":        {"label": "Tube-well motor (3 HP)", "watts": 2200, "surge": 3.5, "hours": 4},
}

# Panels available in inventory.
PANELS = [
    {"code": "JA-550M", "brand": "JA Solar", "watts": 550, "area": 2.58, "price": 26_500},
    {"code": "LR-585N", "brand": "Longi Hi-MO", "watts": 585, "area": 2.62, "price": 29_800},
    {"code": "JK-620N", "brand": "Jinko Tiger Neo", "watts": 620, "area": 2.79, "price": 32_400},
]

# Standard inverter sizes stocked (kW).
INVERTER_SIZES = [3, 5, 6, 8, 10, 12, 15, 20, 25, 30, 50]

# Standard packaged system sizes (kW).
STANDARD_SYSTEM_SIZES = [3, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50]

# Battery block available (lithium LiFePO4).
BATTERY_UNIT = {"code": "PV-LFP-51V100", "brand": "PowerVault",
                "voltage": 51.2, "ah": 100, "kwh": 5.12, "price": 385_000}

# Turnkey cost per kW by system type (PKR) — equipment + structure + labour.
COST_PER_KW = {"on_grid": 155_000, "hybrid": 195_000, "off_grid": 225_000}

SYSTEM_TYPES = {
    "on_grid": {
        "label": "On-Grid",
        "tagline": "Grid-tied, no batteries, lowest cost per unit",
        "batteries": False, "net_metering": True,
        "best_for": "Homes and offices with stable WAPDA/K-Electric supply",
    },
    "hybrid": {
        "label": "Hybrid",
        "tagline": "Grid-tied plus battery backup during outages",
        "batteries": True, "net_metering": True,
        "best_for": "Areas with load-shedding that still want net-metering credit",
    },
    "off_grid": {
        "label": "Off-Grid",
        "tagline": "Fully independent, battery-first design",
        "batteries": True, "net_metering": False,
        "best_for": "Farms, tube-wells and sites with no grid connection",
    },
}

# Protected slab tariffs (PKR per unit) used for the savings model.
TARIFF_SLABS = [
    (100, 22.5), (200, 28.9), (300, 35.2),
    (400, 42.0), (700, 48.8), (10**9, 55.5),
]

NET_METERING_BUYBACK = 21.0   # PKR per exported unit

# Packages the calculator can recommend (mirrors `solar_packages`).
PACKAGES = [
    {"id": 1, "name": "Residential Starter 3 kW On-Grid", "size": 3, "type": "on_grid",
     "panels": "6 x 550 W", "inverter": "3 kW", "battery": "-", "warranty": 10, "price": 465_000},
    {"id": 2, "name": "Residential 5 kW Hybrid", "size": 5, "type": "hybrid",
     "panels": "10 x 550 W", "inverter": "5 kW hybrid", "battery": "2 x 5.12 kWh", "warranty": 10, "price": 1_250_000},
    {"id": 3, "name": "Family 8 kW Hybrid", "size": 8, "type": "hybrid",
     "panels": "15 x 550 W", "inverter": "8 kW hybrid", "battery": "3 x 5.12 kWh", "warranty": 10, "price": 1_720_000},
    {"id": 4, "name": "Commercial 10 kW On-Grid", "size": 10, "type": "on_grid",
     "panels": "18 x 585 W", "inverter": "10 kW", "battery": "-", "warranty": 12, "price": 1_550_000},
    {"id": 5, "name": "Commercial 20 kW On-Grid", "size": 20, "type": "on_grid",
     "panels": "35 x 585 W", "inverter": "20 kW", "battery": "-", "warranty": 12, "price": 3_050_000},
    {"id": 6, "name": "Industrial 50 kW On-Grid", "size": 50, "type": "on_grid",
     "panels": "81 x 620 W", "inverter": "50 kW", "battery": "-", "warranty": 12, "price": 7_400_000},
    {"id": 7, "name": "Agricultural Tube-Well 15 kW Off-Grid", "size": 15, "type": "off_grid",
     "panels": "28 x 550 W", "inverter": "15 kW off-grid", "battery": "4 x 5.12 kWh", "warranty": 8, "price": 3_600_000},
]

PROPERTY_TYPES = ["Residential", "Commercial", "Agricultural", "Industrial"]
