"""Module 6 — Solar System Types

The types of solar system like on-grid ,off-grid and hybrid-systems.
"""
from app.models import SolarSystemType


def get_all_system_types():
    return SolarSystemType.query.all()


def get_system_type_by_id(system_type_id):
    return SolarSystemType.query.get(system_type_id)


def get_system_type_by_code(code):
    return SolarSystemType.query.filter_by(code=code).first()


def create_system_type(
    name,
    code,
    description=None,
    grid_connection=False,
    battery_required=False,
    backup_available=False,
    status="ACTIVE"
):
    system_type = SolarSystemType(
        name=name,
        code=code,
        description=description,
        grid_connection=grid_connection,
        battery_required=battery_required,
        backup_available=backup_available,
        status=status
    )

    return system_type

def compare_system_types(system_type_ids):
    system_types = SolarSystemType.query.filter(
        SolarSystemType.id.in_(system_type_ids),
        SolarSystemType.is_active == True
    ).all()

    return system_types