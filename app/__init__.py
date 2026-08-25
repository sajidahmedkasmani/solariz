"""SolarEase application factory.

Modules 5 (Rule-Based Solar Calculation) and 11 (Contract and Approval System)
are registered as independent blueprints so the rest of the team can plug their
own blueprints in without touching this file beyond one line each.
"""
import os

from flask import Flask, render_template, jsonify

from config import config_map
from .extensions import db
from .blueprints.solar_system_types import solar_system_types_bp
from .blueprints.solar_system_types.api import solar_system_types_api
from .blueprints.customer_requirements import customer_requirements_bp

def create_app(config_name=None):
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(config_map[config_name or os.environ.get("FLASK_ENV", "dev")])
    app.register_blueprint(solar_system_types_bp)
    app.register_blueprint(customer_requirements_bp)

    db.init_app(app)

    from .blueprints.calculator import calculator_bp
    from .blueprints.calculator.api import calculator_api
    from .blueprints.contracts import contracts_bp
    from .blueprints.contracts.api import contracts_api

    app.register_blueprint(calculator_bp)
    app.register_blueprint(calculator_api)
    app.register_blueprint(contracts_bp)
    app.register_blueprint(contracts_api)

    from . import models  # noqa: F401  (register tables)

    @app.route("/")
    def home():
        return render_template("home.html")

    @app.errorhandler(404)
    def not_found(err):
        if _wants_json():
            return jsonify(ok=False, error="Not found"), 404
        return render_template("error.html", code=404,
                               message="That page is not part of SolarEase."), 404

    @app.errorhandler(500)
    def server_error(err):
        db.session.rollback()
        if _wants_json():
            return jsonify(ok=False, error="Internal server error"), 500
        return render_template("error.html", code=500,
                               message="Something broke on our side. Try again."), 500

    @app.cli.command("init-db")
    def init_db():
        """flask init-db — create all tables."""
        db.create_all()
        print("Tables created.")

    @app.template_filter("pkr")
    def pkr(value):
        try:
            return f"{float(value):,.0f}"
        except (TypeError, ValueError):
            return value

    return app


def _wants_json():
    from flask import request
    return request.path.startswith("/api/") or \
        request.accept_mimetypes.best == "application/json"
