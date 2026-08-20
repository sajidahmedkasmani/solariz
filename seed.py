"""Load demo data so both modules can be demonstrated immediately.

    python seed.py
"""
import json

from app import create_app
from app.extensions import db
from datetime import datetime
from app.models import Customer, Quotation
from app.models import SolarSystemType

app = create_app()

CUSTOMERS = [
    dict(full_name="Hassan Raza", email="hassan.raza@example.pk", phone="+92 300 1234567",
         cnic="42101-1234567-8", city="Karachi", address="House 14, Street 7, DHA Phase 6",
         property_type="Residential"),
    dict(full_name="Ayesha Siddiqui", email="ayesha.s@example.pk", phone="+92 321 9876543",
         cnic="35202-7654321-4", city="Lahore", address="42-B, Model Town Link Road",
         property_type="Residential"),
    dict(full_name="Bilal Traders (Pvt) Ltd", email="accounts@bilaltraders.pk",
         phone="+92 42 3577 1234", cnic="—", city="Faisalabad",
         address="Plot 88, Sargodha Road Industrial Estate", property_type="Commercial"),
    dict(full_name="Malik Farms", email="malik.farms@example.pk", phone="+92 333 4455667",
         cnic="36302-1122334-1", city="Multan", address="Chak 45/M, Bosan Road",
         property_type="Agricultural"),
]

QUOTATIONS = [
    dict(quotation_no="QTN-2026-00128", customer_index=0, system_capacity_kw=8,
         system_type="hybrid", equipment_cost=1_050_000, installation_cost=100_000,
         transport_cost=20_000, tax=30_000, discount=50_000, status="APPROVED",
         line_items=[
             {"item": "Solar panels", "spec": "JA Solar 550 W monocrystalline", "qty": 15},
             {"item": "Hybrid inverter", "spec": "8 kW, MPPT, WiFi monitoring", "qty": 1},
             {"item": "Lithium battery", "spec": "PowerVault 51.2 V 100 Ah (5.12 kWh)", "qty": 3},
             {"item": "Mounting structure", "spec": "Hot-dip galvanised, wind rated 150 km/h", "qty": 1},
             {"item": "DC and AC cabling", "spec": "4 sq mm PV wire, 6 sq mm AC, MC4 connectors", "qty": 1},
             {"item": "Protection kit", "spec": "DC isolator, SPD, AC breaker, earthing rod", "qty": 1},
         ]),
    dict(quotation_no="QTN-2026-00131", customer_index=1, system_capacity_kw=5,
         system_type="on_grid", equipment_cost=690_000, installation_cost=70_000,
         transport_cost=15_000, tax=20_000, discount=25_000, status="APPROVED",
         line_items=[
             {"item": "Solar panels", "spec": "Longi Hi-MO 585 W", "qty": 9},
             {"item": "String inverter", "spec": "5 kW on-grid, net-metering ready", "qty": 1},
             {"item": "Mounting structure", "spec": "Elevated MS structure", "qty": 1},
             {"item": "Net-metering kit", "spec": "Bidirectional meter interface", "qty": 1},
         ]),
    dict(quotation_no="QTN-2026-00134", customer_index=2, system_capacity_kw=25,
         system_type="on_grid", equipment_cost=3_400_000, installation_cost=320_000,
         transport_cost=60_000, tax=140_000, discount=120_000, status="APPROVED",
         line_items=[
             {"item": "Solar panels", "spec": "Jinko Tiger Neo 620 W", "qty": 41},
             {"item": "String inverter", "spec": "25 kW three-phase", "qty": 1},
             {"item": "Mounting structure", "spec": "Shed-mount rail system", "qty": 1},
             {"item": "Monitoring", "spec": "Remote plant monitoring gateway", "qty": 1},
         ]),
    dict(quotation_no="QTN-2026-00137", customer_index=3, system_capacity_kw=15,
         system_type="off_grid", equipment_cost=2_900_000, installation_cost=260_000,
         transport_cost=80_000, tax=110_000, discount=0, status="DRAFT",
         line_items=[
             {"item": "Solar panels", "spec": "JA Solar 550 W", "qty": 28},
             {"item": "Off-grid inverter", "spec": "15 kW, tube-well duty", "qty": 1},
             {"item": "Lithium battery", "spec": "PowerVault 5.12 kWh", "qty": 4},
         ]),
]


def run():
    with app.app_context():
        db.drop_all()
        db.create_all()

        customers = []
        for row in CUSTOMERS:
            c = Customer(**row)
            db.session.add(c)
            customers.append(c)
        db.session.flush()

        for row in QUOTATIONS:
            data = dict(row)
            idx = data.pop("customer_index")
            items = data.pop("line_items")
            db.session.add(Quotation(customer_id=customers[idx].id,
                                     line_items_json=json.dumps(items), **data))
        db.session.commit()

        print(f"Seeded {len(CUSTOMERS)} customers and {len(QUOTATIONS)} quotations.")
        print("Approved quotations ready for module 11:")
        for q in Quotation.query.filter_by(status="APPROVED").all():
            print(f"  {q.quotation_no}  {q.customer.full_name:<28} PKR {q.final_amount:>12,.0f}")

    with app.app_context():

        system_types = [
            SolarSystemType(
                name="On-Grid",
                code="on_grid",
                description="A solar system connected directly to the electricity grid.",
                grid_connection=True,
                battery_required=False,
                backup_available=False,
                status="ACTIVE"
            ),

            SolarSystemType(
                name="Off-Grid",
                code="off_grid",
                description="A solar system that operates independently from the electricity grid.",
                grid_connection=False,
                battery_required=True,
                backup_available=True,
                status="ACTIVE"
            ),

            SolarSystemType(
                name="Hybrid",
                code="hybrid",
                description="A solar system that combines solar, battery storage and grid connection.",
                grid_connection=True,
                battery_required=True,
                backup_available=True,
                status="ACTIVE"
            )
        ]

        db.session.add_all(system_types)
        db.session.commit()

        print("Solar system types added successfully.")


if __name__ == "__main__":
    run()
