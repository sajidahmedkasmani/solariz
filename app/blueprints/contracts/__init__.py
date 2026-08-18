from flask import Blueprint

contracts_bp = Blueprint(
    "contracts", __name__,
    url_prefix="/contracts",
    template_folder="../../templates/contracts",
)

from . import routes  # noqa: E402,F401
