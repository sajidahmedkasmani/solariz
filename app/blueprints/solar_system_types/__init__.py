from flask import Blueprint

solar_system_types_bp = Blueprint(
    "solar_system_types",
    __name__,
    url_prefix="/solar-system-types"
)

from . import routes