from flask import jsonify

from ...models import Customer, SolarRequirement
from . import customer_requirements_bp


@customer_requirements_bp.route(
    "/api/<int:requirement_id>",
    methods=["GET"]
)
def get_requirement(requirement_id):

    requirement = SolarRequirement.query.get_or_404(
        requirement_id
    )

    customer = Customer.query.get_or_404(
        requirement.customer_id
    )

    return jsonify({
        "id": requirement.id,

        "customer": {
            "id": customer.id,
            "full_name": customer.full_name,
            "phone": customer.phone,
            "email": customer.email,
        },

        "property": {
            "address": customer.address,
            "city": customer.city,
            "property_type": customer.property_type,
            "roof_area_sqft": requirement.roof_area_sqft,
            "floors": requirement.floors,
        },

        "electricity": {
            "monthly_units": requirement.monthly_units,
            "monthly_bill": requirement.monthly_bill,
            "backup_hours": requirement.backup_hours,
            "connection_type": requirement.connection_type,
        },

        "installation": {
            "type": requirement.installation_type,
            "budget_range": requirement.budget_range,
            "preferred_date": (
                requirement.preferred_date.isoformat()
                if requirement.preferred_date
                else None
            ),
        },

        "appliances": {
            "fans": requirement.fans,
            "lights": requirement.lights,
            "air_conditioners": requirement.ac,
            "refrigerator": requirement.refrigerator,
            "television": requirement.tv,
            "water_pump": requirement.water_pump,
            "computer": requirement.computer,
            "washing_machine": requirement.washing_machine,
        },
    })