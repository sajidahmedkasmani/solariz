from flask import Blueprint, render_template
from app.models import SolarSystemType

solar_system_types_bp = Blueprint('solar_system_types', __name__)

@solar_system_types_bp.route('/')
def index():
    system_types = SolarSystemType.query.all()
    return render_template('solar_system_types/index.html', system_types=system_types)

@solar_system_types_bp.route('/<int:system_type_id>')
def detail(system_type_id):
    system = SolarSystemType.query.get_or_404(system_type_id)
    return render_template('solar_system_types/detail.html', system=system)