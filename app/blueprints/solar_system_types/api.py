from flask import Blueprint, jsonify
from flask import jsonify, request
from ...services import solar_system_types as service


solar_system_types_api = Blueprint(
    "solar_system_types_api",
    __name__,
    url_prefix="/api/v1/solar-system-types"
)


@solar_system_types_api.get("/<int:system_type_id>")
def get_system_type(system_type_id):

    system_type = service.get_system_type_by_id(system_type_id)

    if not system_type:
        return jsonify({
            "success": False,
            "error": "Solar system type not found"
        }), 404

    return jsonify({
        "success": True,
        "data": {
            "id": system_type.id,
            "name": system_type.display_name,
            "code": system_type.code,
            "description": system_type.description,
            "grid_connected": system_type.grid_connected,
            "requires_battery": system_type.requires_battery,
            "is_active": system_type.is_active
        }
    })

@solar_system_types_api.get("/compare")
def compare_system_types_api():

    ids = request.args.get("ids")

    if not ids:
        return jsonify({
            "success": False,
            "error": "Please provide system type IDs"
        }), 400

    system_type_ids = [int(id) for id in ids.split(",")]

    system_types = service.compare_system_types(system_type_ids)

    data = [
        {
            "id": item.id,
            "name": item.display_name,
            "code": item.code,
            "description": item.description,
            "grid_connected": item.grid_connected,
            "requires_battery": item.requires_battery,
            "is_active": item.is_active
        }
        for item in system_types
    ]

    return jsonify({
        "success": True,
        "data": data
    })