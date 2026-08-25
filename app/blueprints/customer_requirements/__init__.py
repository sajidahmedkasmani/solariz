# from flask import Blueprint

# customer_requirements_bp = Blueprint(
#     "customer_requirements",
#     __name__,
#     url_prefix="/customer-requirements",
#     template_folder="../../templates/customer_requirements",
# )
from flask import Blueprint

customer_requirements_bp = Blueprint(
    "customer_requirements",
    __name__,
    url_prefix="/customer-requirements"
)

from . import routes
from . import api