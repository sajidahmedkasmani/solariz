"""SolarEase configuration."""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-solarease-change-me")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_SORT_KEYS = False

    # --- Module 5: engineering constants (tunable without touching code) ---
    SYSTEM_LOSS_FACTOR = 0.20          # 20% derating for wiring/heat/dust/inverter
    PERFORMANCE_RATIO = 0.78           # real-world yield vs nameplate
    BATTERY_DOD = 0.80                 # usable depth of discharge (lithium)
    BATTERY_ROUNDTRIP_EFF = 0.90
    PANEL_AREA_SQM = 2.58              # 550 W tier-1 module footprint
    PANEL_SPACING_FACTOR = 1.25        # walkway + tilt shading allowance
    GRID_EMISSION_FACTOR = 0.50        # kg CO2 per kWh

    # --- Module 11: contract policy ---
    CONTRACT_VALIDITY_DAYS = 15
    CONTRACT_COOLING_OFF_DAYS = 7
    COMPANY_NAME = "SolarEase Energy (Pvt) Ltd"
    COMPANY_NTN = "NTN 4820193-6"
    COMPANY_ADDRESS = "Plot 42, Korangi Industrial Area, Karachi, Pakistan"


class DevConfig(BaseConfig):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "solarease.db")
    )


class ProdConfig(BaseConfig):
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")


config_map = {"dev": DevConfig, "prod": ProdConfig}
