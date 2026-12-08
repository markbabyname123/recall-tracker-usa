#!/usr/bin/env python3
"""Refresh recalls baked into index.html. Keyless: openFDA enforcement reports + NHTSA recalls API.
Optional free OPENFDA_API_KEY secret raises openFDA limits (not needed at this volume).
On any failure the page keeps its current data; a failed vehicle lookup keeps that model's previous records."""
import datetime, json, os, time, urllib.parse
from datautil import fetch_json, read, write, region, js_var, set_data_date, status, warn

MODELS = [("BMW","X5",2023),("Chevrolet","Equinox",2023),("Chevrolet","Silverado 1500",2023),("Chrysler","Pacifica",2023),("Dodge","Durango",2023),
          ("Ford","Bronco",2023),("Ford","Escape",2022),("Ford","Explorer",2023),("Ford","F-150",2023),("GMC","Sierra 1500",2023),("Honda","Accord",2023),
          ("Honda","CR-V",2024),("Honda","Civic",2022),("Hyundai","Elantra",2023),("Hyundai","Tucson",2024),("Jeep","Grand Cherokee",2023),("Jeep","Wrangler",2022),
          ("Kia","Sorento",2024),("Kia","Telluride",2023),("Nissan","Rogue",2023),("Ram","1500",2023),("Subaru","Forester",2022),("Subaru","Outback",2023),
          ("Tesla","Model 3",2023),("Tesla","Model S",2022),("Tesla","Model Y",2024),("Toyota","Camry",2023),("Toyota","RAV4",2024),("Toyota","Tacoma",2024),("Volkswagen","Atlas",2023)]

def tidy(name):
    name = (name or "").strip()
    return name.title().replace("Llc", "LLC").replace("Usa", "USA") if name.isupper() else name

def fda(kind):
    key = os.environ.get("OPENFDA_API_KEY", "").strip()
    url = f"https://api.fda.gov/{kind}/enforcement.json?limit=90&sort=report_date:desc" + (f"&api_key={key}" if key else "")
    d = fetch_json(url)
    out = []
    for r in d["results"]:
        out.append({"kind": kind, "firm": tidy(r.get("recalling_firm", "")), "product": r.get("product_description", ""), "reason": r.get("reason_for_recall", ""),
                    "classification": r.get("classification", ""), "status": r.get("status", ""), "report_date": r.get("report_date", ""),
                    "initiation_date": r.get("recall_initiation_date", ""), "recall_number": r.get("recall_number", ""), "quantity": r.get("product_quantity", ""),
                    "distribution": r.get("distribution_pattern", ""), "code_info": r.get("code_info", ""), "city": r.get("city", ""), "state": r.get("state", ""),
                    "voluntary": r.get("voluntary_mandated", "")})
    return out, d["meta"].get("last_updated", "")

def nhtsa_date(s):
    try: return datetime.datetime.strptime(s, "%d/%m/%Y").strftime("%Y%m%d")
    except Exception: return ""

def vehicles(make, model, year):
    q = urllib.parse.urlencode({"make": make, "model": model, "modelYear": year})
    d = fetch_json(f"https://api.nhtsa.gov/recalls/recallsByVehicle?{q}")
    out = []
    for r in d.get("results", []):
        out.append({"make": make, "model": model, "year": year, "campaign": r.get("NHTSACampaignNumber", ""), "component": (r.get("Component") or "").title(),
                    "summary": r.get("Summary", ""), "consequence": r.get("Consequence", ""), "remedy": r.get("Remedy", ""),
                    "report_date": nhtsa_date(r.get("ReportReceivedDate", "")), "park_it": bool(r.get("parkIt")), "park_outside": bool(r.get("parkOutSide")),
                    "ota": bool(r.get("overTheAirUpdate")), "manufacturer": r.get("Manufacturer", "")})
    return out

def main():
    html = read()
    old = json.loads(region(html, "DATA").split("=", 1)[1].strip().rstrip(";"))
    try:
        food, upd1 = fda("food"); drug, upd2 = fda("drug")
    except Exception as e:
        warn(f"openFDA unavailable, keeping current FDA data: {e}")
        food = [r for r in old["fda"] if r["kind"] == "food"]; drug = [r for r in old["fda"] if r["kind"] == "drug"]
        upd1 = upd2 = (old.get("meta") or {}).get("fda_updated", "")
    veh, failed = [], 0
    for mk, md, yr in MODELS:
        try:
            veh += vehicles(mk, md, yr); time.sleep(0.4)
        except Exception as e:
            failed += 1; warn(f"NHTSA {mk} {md} {yr} failed ({e}); keeping previous records")
            veh += [v for v in old["vehicles"] if v["make"] == mk and v["model"] == md and v["year"] == yr]
    if len(food) + len(drug) < 50 or len(veh) < 30:
        warn("refresh returned too little data; keeping current page"); status(result="skipped", reason="too little data"); return
    upd = max(upd1, upd2)
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    data = {"fda": food + drug, "vehicles": veh, "meta": {"retrieved": today, "fda_updated": upd, "vehicle_models": len(MODELS)}}
    write(region(html, "DATA", js_var("DATA", data)))
    set_data_date(today)
    status(result="updated", fda=len(food) + len(drug), vehicles=len(veh), nhtsa_failed=failed, fda_last_updated=upd)

if __name__ == "__main__":
    main()
