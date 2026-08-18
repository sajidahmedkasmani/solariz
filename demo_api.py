"""Walk both modules end to end through the API. Run: python demo_api.py"""
from app import create_app

app = create_app()
c = app.test_client()


def show(label, value):
    print(f"  {label:<34} {value}")


print("\n=== MODULE 5 — sizing =========================================")
payload = {"monthly_units": 900, "city": "Karachi", "system_type": "hybrid",
           "roof_area_sqft": 900, "backup_hours": 4, "budget": 1_500_000,
           "appliances": {"fan": 6, "led_light": 12, "air_conditioner": 2,
                          "refrigerator": 1, "television": 2, "water_pump": 1}}
d = c.post("/api/v1/calculator/estimate", json=payload).get_json()["data"]
show("Basis", d["basis"])
show("Peak sun hours", d["location"]["peak_sun_hours"])
show("Base -> adjusted -> recommended",
     f'{d["capacity"]["base_kw"]} -> {d["capacity"]["adjusted_kw"]} -> {d["capacity"]["recommended_kw"]} kW')
show("Panels", f'{d["array"]["panel_count"]} x {d["array"]["panel"]["watts"]} W')
show("Inverter", f'{d["inverter"]["size_kw"]} kW')
show("Battery", f'{d["battery"]["installed_kwh"]} kWh ({d["battery"]["units"]} units)')
show("Roof fits", d["roof"]["fits"])
show("Estimated cost", f'PKR {d["financials"]["estimated_cost"]:,}')
show("Monthly saving / payback",
     f'PKR {d["financials"]["monthly_saving"]:,} / {d["financials"]["payback_years"]} years')
print("  Notes:")
for n in d["notes"]:
    print(f"    [{n['level']}] {n['text'][:88]}")

print("\n  Validation:")
bad = c.post("/api/v1/calculator/estimate", json={"city": "Lahore"})
show(f"empty input -> {bad.status_code}", bad.get_json()["error"][:70])

saved = c.post("/api/v1/calculator/estimates", json=payload).get_json()["data"]
show("Saved reference", saved["reference"])

print("\n=== MODULE 11 — agreement =====================================")
B = "/api/v1/contracts"
created = c.post(B, json={"quotation_no": "QTN-2026-00128"})
no = created.get_json()["data"]["contract_no"]
show(f"Created ({created.status_code})", no)
show("Clauses / milestones",
     f'{len(created.get_json()["data"]["clauses"])} clauses, '
     f'{len(created.get_json()["data"]["schedule"])} milestones')

dup = c.post(B, json={"quotation_no": "QTN-2026-00128"})
show(f"Duplicate blocked ({dup.status_code})", dup.get_json()["error"][:70])

early = c.post(f"{B}/{no}/sign", json={"signatory_name": "Hassan Raza", "agreed": True})
show(f"Sign while DRAFT ({early.status_code})", early.get_json()["error"][:70])

c.post(f"{B}/{no}/send")
show("Status", c.get(f"{B}/{no}").get_json()["data"]["status"])

wrong = c.post(f"{B}/{no}/sign", json={"signatory_name": "Ali Khan", "agreed": True})
show(f"Wrong name ({wrong.status_code})", wrong.get_json()["error"][:70])

unticked = c.post(f"{B}/{no}/sign", json={"signatory_name": "Hassan Raza", "agreed": False})
show(f"Box unticked ({unticked.status_code})", unticked.get_json()["error"][:70])

ok = c.post(f"{B}/{no}/sign", json={"signatory_name": "Hassan Raza",
                                    "cnic": "42101-1234567-8", "agreed": True})
receipt = ok.get_json()["receipt"]
show("Signed", receipt["signed_at"])
show("Verification code", receipt["verification_code"])
show("Document hash", receipt["document_hash"][:40] + "…")
show("Verify", c.get(f"{B}/{no}/verify").get_json()["data"]["verified"])
show("Audit trail", [e["event"] for e in c.get(f"{B}/{no}/audit").get_json()["data"]])

pdf = c.get(f"{B}/{no}/pdf")
show("PDF", f'{pdf.status_code} · {len(pdf.data):,} bytes · magic {pdf.data[:4]!r}')

print("\n=== HTML pages ================================================")
for path in ["/", "/calculator/", "/calculator/estimates",
             f"/calculator/estimates/{saved['reference']}",
             "/contracts/", f"/contracts/{no}"]:
    r = c.get(path)
    print(f"  {r.status_code}  {path}")
print()
