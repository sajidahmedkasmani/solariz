from flask import jsonify

from . import solar_system_types_bp


@solar_system_types_bp.get("/")
def index():
    return jsonify({
        "module": "Solar System Types",
        "status": "working"
    })