"""SolarEase models used by modules 5 and 11.

`Customer` and `Quotation` are trimmed stand-ins for the tables owned by other
team members — they carry only the columns modules 5 and 11 read, so the two
modules can be developed and demoed independently. Replace them with the shared
models at integration time; the foreign keys already line up.
"""
from datetime import datetime, timedelta
import json
import secrets

from ..extensions import db
# from .blueprints.solar_system_types import solar_system_types_bp


# --------------------------------------------------------------------------- #
# Shared stand-ins
# --------------------------------------------------------------------------- #
class Customer(db.Model):
    __tablename__ = "customers"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True)
    phone = db.Column(db.String(30))
    cnic = db.Column(db.String(20))
    city = db.Column(db.String(60))
    address = db.Column(db.String(255))
    property_type = db.Column(db.String(40), default="Residential")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    estimates = db.relationship("SolarEstimate", backref="customer", lazy=True)
    contracts = db.relationship("Contract", backref="customer", lazy=True)

    def to_dict(self):
        return {"id": self.id, "full_name": self.full_name, "email": self.email,
                "phone": self.phone, "cnic": self.cnic, "city": self.city,
                "address": self.address, "property_type": self.property_type}


class Quotation(db.Model):
    """Minimal quotation record — module 11 turns an APPROVED one into a contract."""
    __tablename__ = "quotations"
    id = db.Column(db.Integer, primary_key=True)
    quotation_no = db.Column(db.String(40), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False)
    system_capacity_kw = db.Column(db.Float, nullable=False)
    system_type = db.Column(db.String(20), default="hybrid")
    equipment_cost = db.Column(db.Float, default=0)
    installation_cost = db.Column(db.Float, default=0)
    transport_cost = db.Column(db.Float, default=0)
    tax = db.Column(db.Float, default=0)
    discount = db.Column(db.Float, default=0)
    status = db.Column(db.String(30), default="APPROVED")
    line_items_json = db.Column(db.Text, default="[]")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    customer = db.relationship("Customer", backref="quotations")

    @property
    def line_items(self):
        return json.loads(self.line_items_json or "[]")

    @property
    def final_amount(self):
        return round((self.equipment_cost + self.installation_cost +
                      self.transport_cost + self.tax) - self.discount, 2)

    def to_dict(self):
        return {"id": self.id, "quotation_no": self.quotation_no,
                "customer": self.customer.to_dict() if self.customer else None,
                "system_capacity_kw": self.system_capacity_kw,
                "system_type": self.system_type,
                "equipment_cost": self.equipment_cost,
                "installation_cost": self.installation_cost,
                "transport_cost": self.transport_cost, "tax": self.tax,
                "discount": self.discount, "final_amount": self.final_amount,
                "status": self.status, "line_items": self.line_items}


# --------------------------------------------------------------------------- #
# Module 5
# --------------------------------------------------------------------------- #
class SolarEstimate(db.Model):
    """A saved run of the calculator. Keeps the inputs AND the outputs so a
    quotation raised months later can still show what the customer was shown."""
    __tablename__ = "solar_estimates"
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(30), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True)

    city = db.Column(db.String(60))
    property_type = db.Column(db.String(40))
    system_type = db.Column(db.String(20))
    monthly_units = db.Column(db.Float)
    monthly_bill = db.Column(db.Float)
    roof_area_sqft = db.Column(db.Float)
    backup_hours = db.Column(db.Float)
    budget = db.Column(db.Float)

    recommended_kw = db.Column(db.Float)
    panel_count = db.Column(db.Integer)
    battery_kwh = db.Column(db.Float)
    estimated_cost = db.Column(db.Float)
    monthly_saving = db.Column(db.Float)
    payback_years = db.Column(db.Float)

    input_json = db.Column(db.Text)
    result_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @staticmethod
    def new_reference():
        return f"EST-{datetime.utcnow():%Y}-{secrets.randbelow(90000) + 10000}"

    @property
    def result(self):
        return json.loads(self.result_json or "{}")

    def to_dict(self):
        return {
            "id": self.id, "reference": self.reference,
            "customer_id": self.customer_id, "city": self.city,
            "property_type": self.property_type, "system_type": self.system_type,
            "monthly_units": self.monthly_units, "recommended_kw": self.recommended_kw,
            "panel_count": self.panel_count, "battery_kwh": self.battery_kwh,
            "estimated_cost": self.estimated_cost, "monthly_saving": self.monthly_saving,
            "payback_years": self.payback_years,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# --------------------------------------------------------------------------- #
# Module 11
# --------------------------------------------------------------------------- #
CONTRACT_STATUSES = [
    "DRAFT", "SENT", "VIEWED", "CHANGES_REQUESTED",
    "SIGNED", "DECLINED", "EXPIRED", "CANCELLED",
]

# Only these moves are legal. Anything else returns 409 from the API.
ALLOWED_TRANSITIONS = {
    "DRAFT": {"SENT", "CANCELLED"},
    "SENT": {"VIEWED", "SIGNED", "DECLINED", "CHANGES_REQUESTED", "EXPIRED", "CANCELLED"},
    "VIEWED": {"SIGNED", "DECLINED", "CHANGES_REQUESTED", "EXPIRED", "CANCELLED"},
    "CHANGES_REQUESTED": {"DRAFT", "SENT", "CANCELLED"},
    "SIGNED": set(),
    "DECLINED": {"DRAFT"},
    "EXPIRED": {"DRAFT"},
    "CANCELLED": set(),
}


class Contract(db.Model):
    __tablename__ = "contracts"
    id = db.Column(db.Integer, primary_key=True)
    contract_no = db.Column(db.String(40), unique=True, nullable=False)
    quotation_id = db.Column(db.Integer, db.ForeignKey("quotations.id"), nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False)

    status = db.Column(db.String(30), default="DRAFT", nullable=False)
    version = db.Column(db.Integer, default=1)

    # Snapshot of commercial terms at the moment the contract was raised.
    system_capacity_kw = db.Column(db.Float)
    system_type = db.Column(db.String(20))
    contract_value = db.Column(db.Float)
    installation_days = db.Column(db.Integer, default=21)
    start_date = db.Column(db.Date)
    expiry_date = db.Column(db.Date)

    scope_json = db.Column(db.Text, default="[]")
    equipment_json = db.Column(db.Text, default="[]")
    schedule_json = db.Column(db.Text, default="[]")   # payment milestones
    clauses_json = db.Column(db.Text, default="[]")
    warranty_json = db.Column(db.Text, default="[]")

    # Digital acceptance evidence
    signed_at = db.Column(db.DateTime)
    signatory_name = db.Column(db.String(120))
    signatory_cnic = db.Column(db.String(20))
    signatory_ip = db.Column(db.String(64))
    signatory_agent = db.Column(db.String(255))
    document_hash = db.Column(db.String(64))
    verification_code = db.Column(db.String(12))

    decline_reason = db.Column(db.Text)
    change_request = db.Column(db.Text)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    quotation = db.relationship("Quotation", backref="contracts")
    events = db.relationship("ContractEvent", backref="contract", lazy=True,
                             cascade="all, delete-orphan",
                             order_by="ContractEvent.created_at")

    # -- JSON helpers ------------------------------------------------------- #
    def _get(self, field):
        return json.loads(getattr(self, field) or "[]")

    @property
    def scope(self):      return self._get("scope_json")
    @property
    def equipment(self):  return self._get("equipment_json")
    @property
    def schedule(self):   return self._get("schedule_json")
    @property
    def clauses(self):    return self._get("clauses_json")
    @property
    def warranty(self):   return self._get("warranty_json")

    # -- State -------------------------------------------------------------- #
    @property
    def is_signable(self):
        return self.status in ("SENT", "VIEWED") and not self.is_expired

    @property
    def is_expired(self):
        return bool(self.expiry_date and self.expiry_date < datetime.utcnow().date()
                    and self.status not in ("SIGNED", "CANCELLED"))

    @property
    def days_left(self):
        if not self.expiry_date:
            return None
        return (self.expiry_date - datetime.utcnow().date()).days

    @property
    def cooling_off_ends(self):
        if not self.signed_at:
            return None
        return (self.signed_at + timedelta(days=7)).date()

    def can_move_to(self, new_status):
        return new_status in ALLOWED_TRANSITIONS.get(self.status, set())

    @staticmethod
    def new_number():
        return f"AGR-{datetime.utcnow():%Y}-{secrets.randbelow(90000) + 10000}"

    def to_dict(self, deep=False):
        data = {
            "contract_no": self.contract_no,
            "status": self.status,
            "version": self.version,
            "quotation_no": self.quotation.quotation_no if self.quotation else None,
            "customer": self.customer.to_dict() if self.customer else None,
            "system_capacity_kw": self.system_capacity_kw,
            "system_type": self.system_type,
            "contract_value": self.contract_value,
            "installation_days": self.installation_days,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "days_left": self.days_left,
            "is_signable": self.is_signable,
            "signed_at": self.signed_at.isoformat() if self.signed_at else None,
            "signatory_name": self.signatory_name,
            "document_hash": self.document_hash,
            "verification_code": self.verification_code,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if deep:
            data.update({
                "scope": self.scope, "equipment": self.equipment,
                "schedule": self.schedule, "clauses": self.clauses,
                "warranty": self.warranty,
                "decline_reason": self.decline_reason,
                "change_request": self.change_request,
                "events": [e.to_dict() for e in self.events],
            })
        return data


class ContractEvent(db.Model):
    """Append-only audit trail. Nothing in module 11 mutates a contract without
    writing one of these."""
    __tablename__ = "contract_events"
    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("contracts.id"), nullable=False)
    event = db.Column(db.String(40), nullable=False)
    actor = db.Column(db.String(120))
    detail = db.Column(db.Text)
    ip_address = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {"event": self.event, "actor": self.actor, "detail": self.detail,
                "ip_address": self.ip_address,
                "created_at": self.created_at.isoformat() if self.created_at else None}

# --------------------------------------------------------------------------- #
# Module 6
# --------------------------------------------------------------------------- #

class SolarSystemType(db.Model):
    __tablename__ = "solar_system_types"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)

    grid_connection = db.Column(db.Boolean, default=False)
    battery_required = db.Column(db.Boolean, default=False)
    backup_available = db.Column(db.Boolean, default=False)

    status = db.Column(db.String(20), default="ACTIVE")

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

# --------------------------------------------------------------------------- #
# Module 4
# --------------------------------------------------------------------------- #

class SolarRequirement(db.Model):
    __tablename__ = "solar_requirements"

    id = db.Column(db.Integer, primary_key=True)

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id"),
        nullable=False
    )

    floors = db.Column(db.Integer)
    roof_area_sqft = db.Column(db.Float)

    monthly_units = db.Column(db.Float)
    monthly_bill = db.Column(db.Float)
    backup_hours = db.Column(db.Float)

    installation_type = db.Column(db.String(40))
    budget_range = db.Column(db.String(60))
    preferred_date = db.Column(db.Date)
    connection_type = db.Column(db.String(30))

    ac = db.Column(db.Integer, default=0)
    fans = db.Column(db.Integer, default=0)
    lights = db.Column(db.Integer, default=0)
    tv = db.Column(db.Integer, default=0)
    refrigerator = db.Column(db.Integer, default=0)
    water_pump = db.Column(db.Integer, default=0)
    computer = db.Column(db.Integer, default=0)
    washing_machine = db.Column(db.Integer, default=0)

    customer = db.relationship(
        "Customer",
        backref=db.backref("solar_requirements", lazy=True)
    )