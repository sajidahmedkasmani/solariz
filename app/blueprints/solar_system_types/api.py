from flask import Blueprint, jsonify

from ...services import solar_system_types as service


solar_system_types_api = Blueprint(
    "solar_system_types_api",
    __name__,
    url_prefix="/api/v1/solar-system-types"
)


@solar_system_types_api.get("/")
def get_system_types():
    system_types = service.get_all_system_types()

    return jsonify({
        "success": True,
        "data": [
            {
                "id": item.id,
                "name": item.display_name,
                "code": item.code,
                "description": item.description,
                "grid_connected": item.grid_connected,
                "requires_battery": item.requires_battery,
                "backup_available": item.backup_available,
                "status": item.status
            }
            for item in system_types
        ]
    })