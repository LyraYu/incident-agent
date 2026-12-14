"""
Builds data/plant_dataset.xlsx: a synthetic dataset for a fictional wafer fab.

Every plant, tool, vendor, person, lot and reading here is made up. The
script is deterministic (fixed seed), so the workbook can be rebuilt and
checked at any time:

    python scripts/make_dataset.py

Random background rows fill the history, but every row that decides a test
verdict is written by hand below, so the expected results stay readable.
Background rows are kept older than 2026-08-10, which keeps them outside
the 30-day recurrence window of every open incident (2026-09-15).
"""

import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

SEED = 7
OUT = Path(__file__).resolve().parent.parent / "data" / "plant_dataset.xlsx"
rng = random.Random(SEED)

# --- Equipment and people ---------------------------------------------------

EQUIPMENT = [
    # id, name, tool_type, line, bay, vendor, model, year, process_area, engineer
    ("EQ001", "Etcher-07", "Etcher", "Line A", "Bay 1", "Vector Plasma Systems", "VP-4200", 2021, "Etch", "ENG001"),
    ("EQ002", "CMP-04", "CMP", "Line A", "Bay 2", "Meridian Surface Tech", "MS-300", 2020, "CMP", "ENG002"),
    ("EQ003", "CVD-02", "CVD", "Line B", "Bay 3", "Kestrel Thin Film", "KT-Deposit 9", 2022, "Deposition", "ENG003"),
    ("EQ004", "Litho-03", "Litho", "Line B", "Bay 4", "Aperture Optics", "AO-Scan 7", 2019, "Lithography", "ENG004"),
    ("EQ005", "Implant-02", "Implant", "Line C", "Bay 5", "Ionway", "IW-650", 2018, "Implant", "ENG003"),
    ("EQ006", "PVD-05", "PVD", "Line C", "Bay 6", "Kestrel Thin Film", "KT-Sputter 4", 2023, "Metallization", "ENG003"),
    ("EQ007", "Diffusion-01", "Diffusion", "Line D", "Bay 7", "Hearth Thermal", "HT-Furnace 2", 2017, "Thermal", "ENG004"),
    ("EQ008", "CDSEM-02", "Metrology", "Line D", "Bay 8", "Northlight Metrology", "NL-CD5", 2022, "Metrology", "ENG004"),
]

ENGINEERS = [
    # id, name, role, specialty, shift
    ("ENG001", "Marcus Lee", "Equipment Engineer", "Etcher", "Day"),
    ("ENG002", "Siti Rahman", "Equipment Engineer", "CMP", "Day"),
    ("ENG003", "Daniel Ong", "Equipment Engineer", "Deposition and Implant", "Night"),
    ("ENG004", "Priya Nair", "Equipment Engineer", "Litho and Metrology", "Day"),
    ("ENG005", "Kevin Goh", "Senior Equipment Engineer", "All Tools", "Day"),
    ("ENG006", "Hannah Lim", "Process Engineer", "Plasma and Deposition Process", "Day"),
    ("ENG007", "Rachel Teo", "Engineering Manager", "Fab Equipment", "Day"),
    # The vendor desk is listed by name, not by role: escalation targets
    # are resolved by role first, then by name.
    ("ENG008", "Vendor Support", "External Support Desk", "All Vendors", "24x7"),
    ("ENG009", "Aisha Karim", "Manufacturing Supervisor", "Lines A-D", "Day"),
    ("ENG010", "Ben Yeo", "Senior Process Engineer", "Lithography Process", "Night"),
]


def email(name):
    return name.lower().replace(" ", ".") + "@example.com"


# --- Alarms and SOPs ---------------------------------------------------------

ALARMS = [
    # code, severity, description, probable causes, tool type, SOP steps
    ("RFP110", "High", "RF Power Fluctuation", ["RF Generator", "RF Cable", "Matching Network"], "Etcher",
     ["Compare RF forward and reflected power with a golden run",
      "Inspect RF cable connectors for heat marks or looseness",
      "Check matching network tuning positions",
      "Run generator output calibration",
      "Escalate to vendor if the alarm repeats after all checks"]),
    ("VLK220", "High", "Chamber Vacuum Leak", ["Door Seal", "Foreline Valve", "Pump Wear"], "Etcher",
     ["Review base pressure trend", "Inspect and clean door seal",
      "Check foreline valve operation", "Run helium leak check"]),
    ("THT305", "Medium", "Chamber Temperature High", ["Heater Controller", "Chiller Flow", "Thermocouple Drift"], "Etcher",
     ["Compare thermocouple reading with reference probe", "Check chiller flow and setpoint",
      "Inspect heater controller log"]),
    ("SLF140", "Medium", "Slurry Flow Low", ["Slurry Pump", "Clogged Filter", "Supply Line Kink"], "CMP",
     ["Check slurry flow meter against setpoint", "Inspect and replace slurry filter if needed",
      "Inspect supply line for kinks", "Verify slurry pump pressure"]),
    ("PDP150", "Medium", "Pad Pressure High", ["Pressure Regulator", "Pad Wear", "Carrier Head Seal"], "CMP",
     ["Verify downforce calibration", "Measure pad thickness", "Inspect carrier head seal"]),
    ("EPD160", "Low", "Endpoint Detection Failure", ["Optical Window Haze", "Sensor Cable", "Recipe Setting"], "CMP",
     ["Clean optical window", "Check sensor cable", "Review endpoint recipe settings"]),
    ("PFD210", "High", "Precursor Flow Deviation", ["Mass Flow Controller", "Gas Line Blockage", "Precursor Supply"], "CVD",
     ["Compare MFC actual flow with setpoint", "Check precursor bottle level and supply valve",
      "Purge and inspect gas line", "Recalibrate or swap the MFC"]),
    ("PRS230", "Medium", "Chamber Pressure Unstable", ["Throttle Valve", "Pump Degradation", "Pressure Gauge"], "CVD",
     ["Review throttle valve position log", "Check pump current", "Cross-check pressure gauge"]),
    ("OVD310", "Low", "Overlay Drift", ["Stage Calibration", "Reticle Heating", "Alignment Mark Quality"], "Litho",
     ["Review overlay trend for the last five lots", "Run stage calibration",
      "Check reticle temperature log", "Re-measure alignment marks on the affected lot"]),
    ("FOC320", "Medium", "Focus Error", ["Wafer Flatness", "Focus Sensor", "Lens Heating"], "Litho",
     ["Check wafer flatness map", "Run focus sensor self-test", "Review lens heating correction"]),
    ("BMC410", "Medium", "Beam Current Low", ["Ion Source Wear", "Extraction Electrode", "Gas Feed"], "Implant",
     ["Check source hours against replacement limit", "Inspect extraction electrode",
      "Verify source gas feed pressure"]),
    ("ARC520", "High", "Arc Count High", ["Target Contamination", "Shield Flaking", "Power Supply"], "PVD",
     ["Review arc count trend", "Inspect shields for flaking", "Check target surface",
      "Run power supply diagnostics"]),
    ("FTD610", "Medium", "Furnace Temperature Deviation", ["Heater Zone", "Profile Thermocouple", "Controller Tuning"], "Diffusion",
     ["Run temperature profile check", "Inspect heater zone outputs", "Review controller tuning"]),
    ("SCN710", "Low", "Scan Timeout", ["Recipe Queue", "Stage Encoder", "Network Link"], "Metrology",
     ["Clear recipe queue", "Check stage encoder log", "Verify tool network link"]),
]

ACTIONS = {
    "RF Generator": "Calibrated RF generator output; drift back within limit",
    "RF Cable": "Re-seated RF cable connector at the matching network; RF trace back to baseline",
    "Matching Network": "Retuned matching network capacitors; monitored two lots",
    "Door Seal": "Cleaned and replaced door seal O-ring",
    "Foreline Valve": "Replaced foreline valve actuator",
    "Pump Wear": "Swapped dry pump; base pressure recovered",
    "Heater Controller": "Reset heater controller and updated firmware",
    "Chiller Flow": "Cleared chiller filter; flow restored",
    "Thermocouple Drift": "Replaced thermocouple",
    "Slurry Pump": "Rebuilt slurry pump head",
    "Clogged Filter": "Replaced slurry filter cartridge",
    "Supply Line Kink": "Rerouted slurry supply line",
    "Pressure Regulator": "Recalibrated pressure regulator",
    "Pad Wear": "Replaced polishing pad",
    "Carrier Head Seal": "Replaced carrier head seal",
    "Optical Window Haze": "Cleaned optical endpoint window",
    "Sensor Cable": "Replaced endpoint sensor cable",
    "Recipe Setting": "Corrected endpoint threshold in recipe",
    "Mass Flow Controller": "Swapped mass flow controller with a calibrated spare",
    "Gas Line Blockage": "Purged gas line and replaced inline filter",
    "Precursor Supply": "Changed precursor bottle",
    "Throttle Valve": "Cleaned throttle valve",
    "Pump Degradation": "Scheduled pump rebuild; pressure stable",
    "Pressure Gauge": "Replaced capacitance gauge",
    "Stage Calibration": "Ran full stage calibration",
    "Reticle Heating": "Adjusted reticle heating correction",
    "Alignment Mark Quality": "Switched to alternate alignment marks",
    "Wafer Flatness": "Flagged incoming wafers to supplier",
    "Focus Sensor": "Recalibrated focus sensor",
    "Lens Heating": "Updated lens heating model",
    "Ion Source Wear": "Replaced ion source",
    "Extraction Electrode": "Cleaned extraction electrode",
    "Gas Feed": "Replaced source gas regulator",
    "Target Contamination": "Burned in target after clean",
    "Shield Flaking": "Replaced chamber shields",
    "Power Supply": "Replaced DC power supply module",
    "Heater Zone": "Replaced zone 3 heater element",
    "Profile Thermocouple": "Replaced profile thermocouple",
    "Controller Tuning": "Retuned PID controller",
    "Recipe Queue": "Cleared stuck recipe queue",
    "Stage Encoder": "Cleaned stage encoder strip",
    "Network Link": "Replaced tool network switch port",
}

TYPE_OF = {e[0]: e[2] for e in EQUIPMENT}
ALARMS_BY_TYPE = {}
for a in ALARMS:
    ALARMS_BY_TYPE.setdefault(a[4], []).append(a)

# --- Open incidents (the cases under investigation) -------------------------

TODAY = "2026-09-15"
CURRENT = [
    # id, time, equipment, alarm, lot, downtime, notes
    ("INC001", "09:40", "EQ001", "RFP110", "LOT2104", 52,
     "Reflected power spiking; operator says the same alarm came up twice last week"),
    ("INC002", "11:05", "EQ002", "SLF140", "LOT2107", 22,
     "Flow dropped below setpoint after the morning filter change"),
    ("INC003", "12:20", "EQ003", "PFD210", "LOT2110", 38,
     "MFC actual flow reading below setpoint"),
    ("INC004", "13:50", "EQ004", "OVD310", "LOT2112", 14,
     "Overlay out of spec on first wafer of the lot"),
    ("INC005", "14:30", "EQ005", "BMC410", None, 25,
     "Seen on a qualification wafer; no production lot on the tool"),
    ("INC006", "15:15", "EQ006", "ARC520", None, 9,
     "Arc count jumped during idle burn-in; no production lot on the tool"),
]

# History rows that decide verdicts (recurrence windows) and must be cited.
KEY_HISTORY = [
    ("H091", "2026-09-10 14:20", "EQ001", "RFP110", "LOT2088", 35, "RF Cable", "Medium"),
    ("H092", "2026-09-12 08:55", "EQ001", "RFP110", "LOT2096", 41, "Matching Network", "Medium"),
    ("H093", "2026-08-28 17:10", "EQ001", "RFP110", "LOT2061", 28, "RF Generator", "Low"),
    ("H094", "2026-08-30 10:15", "EQ002", "SLF140", "LOT2066", 15, "Clogged Filter", "Low"),
]

# --- Builders ---------------------------------------------------------------


def rand_time(start, end):
    """Random timestamp on a 5-minute grid between two dates."""
    a = datetime.fromisoformat(start)
    b = datetime.fromisoformat(end)
    minutes = rng.randrange(int((b - a).total_seconds() // 300)) * 5
    return a + timedelta(minutes=minutes)


def build_history(n=100):
    key_ids = {k[0] for k in KEY_HISTORY}
    rows = []
    for i in range(1, n + 1):
        hid = f"H{i:03d}"
        if hid in key_ids:
            k = next(k for k in KEY_HISTORY if k[0] == hid)
            rows.append({
                "incident_id": k[0], "timestamp": k[1], "equipment_id": k[2],
                "alarm_code": k[3], "affected_lot": k[4], "downtime_minutes": k[5],
                "root_cause": k[6], "corrective_action": ACTIONS[k[6]],
                "closure_status": "Closed", "product_impact": k[7],
            })
            continue
        eq = rng.choice(EQUIPMENT)
        alarm = rng.choice(ALARMS_BY_TYPE[eq[2]])
        cause = rng.choice(alarm[3])
        ts = rand_time("2026-01-05", "2026-08-10")
        rows.append({
            "incident_id": hid, "timestamp": ts.strftime("%Y-%m-%d %H:%M"),
            "equipment_id": eq[0], "alarm_code": alarm[0],
            "affected_lot": f"LOT{rng.randint(1001, 2050)}",
            "downtime_minutes": rng.choice([10, 15, 20, 25, 30, 40, 55, 70, 95]),
            "root_cause": cause, "corrective_action": ACTIONS[cause],
            "closure_status": "Closed",
            "product_impact": rng.choice(["Low", "Low", "Medium", "High"]),
        })
    return pd.DataFrame(rows)


def build_maintenance(n=60):
    names = [e[1] for e in ENGINEERS if e[2] == "Equipment Engineer"]
    remarks = ["Completed without issue", "Calibration passed",
               "Minor abnormality observed", "Parts replaced per schedule"]
    rows = []
    for i in range(1, n + 1):
        eq = rng.choice(EQUIPMENT)
        rows.append({
            "maintenance_id": f"PM{i:03d}",
            "maintenance_date": rand_time("2026-02-01", "2026-09-05").strftime("%Y-%m-%d"),
            "equipment_id": eq[0],
            "maintenance_type": rng.choice(["Preventive", "Calibration", "Corrective"]),
            "component": eq[8], "engineer": rng.choice(names),
            "remarks": rng.choice(remarks), "status": "Closed",
        })
    # Hand-written: the latest records on the tools under investigation.
    extra = [
        ("2026-09-08", "EQ001", "Corrective", "RF Delivery", "Marcus Lee",
         "RF cable swapped with a spare from stores; connector torque not recorded"),
        ("2026-09-14", "EQ002", "Preventive", "Slurry Delivery", "Siti Rahman",
         "Slurry filter replaced; flow not re-verified after the change"),
        ("2026-09-11", "EQ003", "Calibration", "Gas Delivery", "Daniel Ong",
         "MFC zero offset adjusted; within tolerance"),
        ("2026-09-09", "EQ004", "Calibration", "Stage", "Priya Nair",
         "Stage calibration passed"),
    ]
    for j, (d, eq, t, comp, who, rem) in enumerate(extra, start=n + 1):
        rows.append({"maintenance_id": f"PM{j:03d}", "maintenance_date": d,
                     "equipment_id": eq, "maintenance_type": t, "component": comp,
                     "engineer": who, "remarks": rem, "status": "Closed"})
    return pd.DataFrame(rows)


BASE = {"rf_power": 100.0, "chamber_temp": 50.0, "gas_flow": 25.0,
        "pressure": 1.0, "vibration": 0.25}
NOISE = {"rf_power": 2.0, "chamber_temp": 1.0, "gas_flow": 0.3,
         "pressure": 0.015, "vibration": 0.02}
# Which channel moves at the alarm, and to what value (None: nothing moves).
DEVIATION = {
    "INC001": ("rf_power", 44.0),
    "INC002": ("vibration", 0.61),
    "INC003": ("gas_flow", 17.8),
    "INC004": None,
    "INC005": None,
    "INC006": ("pressure", 1.32),
}


def build_sensors():
    rows = []
    for inc, hhmm, eq, *_ in CURRENT:
        t0 = datetime.fromisoformat(f"{TODAY} {hhmm}")
        dev = DEVIATION[inc]
        for k, offset in enumerate([-15, -10, -5, -2, 0, 3, 6]):
            point = {c: round(BASE[c] + rng.uniform(-NOISE[c], NOISE[c]), 3) for c in BASE}
            if dev and offset >= -2:
                ch, val = dev
                # Ramp in at -2 min, full deviation from the alarm onward.
                frac = 0.5 if offset == -2 else 1.0
                point[ch] = round(BASE[ch] + (val - BASE[ch]) * frac
                                  + rng.uniform(-NOISE[ch], NOISE[ch]) / 2, 3)
            rows.append({"incident_id": inc,
                         "timestamp": (t0 + timedelta(minutes=offset)).strftime("%Y-%m-%d %H:%M"),
                         "equipment_id": eq, **point})
    return pd.DataFrame(rows)


def build_lots():
    rows = []
    products = ["Logic-N7", "Logic-N12", "Sensor-B", "Power-H"]
    for i, n in enumerate(range(2051, 2116)):
        eq = rng.choice(EQUIPMENT)[0]
        rows.append({"lot_id": f"LOT{n}", "product_family": rng.choice(products),
                     "current_equipment_id": eq,
                     "start_time": (datetime(2026, 8, 1, 7) + timedelta(hours=11 * i)).strftime("%Y-%m-%d %H:%M"),
                     "status": rng.choice(["WIP", "WIP", "Hold"]),
                     "wafer_count": rng.choice([24, 25]),
                     "priority": rng.choice(["Normal", "Normal", "Hot"])})
    df = pd.DataFrame(rows)
    for inc in CURRENT:   # the affected lots sit on their tools, on hold
        if inc[4]:
            df.loc[df["lot_id"] == inc[4], ["current_equipment_id", "status"]] = [inc[2], "Hold"]
    return df


def main():
    sheets = {}
    sheets["README"] = pd.DataFrame([
        ("Purpose", "Synthetic data for a tool-using incident investigation agent."),
        ("Origin", "Generated by scripts/make_dataset.py (seed 7). All names, tools, "
                   "vendors, lots and readings are fictional."),
        ("Snapshot", f"Open incidents dated {TODAY}."),
    ], columns=["item", "note"])
    sheets["alarm_reference"] = pd.DataFrame(
        [(a[0], a[1], a[2], ", ".join(a[3]), a[4]) for a in ALARMS],
        columns=["alarm_code", "severity", "description", "probable_causes",
                 "applicable_tool_type"])
    alarm_desc = {a[0]: a[2] for a in ALARMS}
    sheets["current_incidents"] = pd.DataFrame(
        [(c[0], f"{TODAY} {c[1]}", c[2], c[3], alarm_desc[c[3]], c[4], c[5], "Open", c[6])
         for c in CURRENT],
        columns=["incident_id", "timestamp", "equipment_id", "alarm_code",
                 "alarm_description", "affected_lot", "downtime_minutes",
                 "status", "engineer_notes"])
    sheets["engineer_directory"] = pd.DataFrame(
        [(e[0], e[1], e[2], e[3], email(e[1]), e[4]) for e in ENGINEERS],
        columns=["engineer_id", "name", "role", "specialty", "email", "shift"])
    sheets["engineer_feedback"] = pd.DataFrame([
        ("FB001", "H091", "Connector looseness only found after opening the RF enclosure",
         "Accepted", "Inspect RF connectors early when RFP110 repeats"),
        ("FB002", "H092", "Matching network retune fixed the symptom for two days only",
         "Needs improvement", "Compare against a golden RF trace before closing"),
        ("FB003", "H094", "Filter change was not followed by a flow check",
         "Accepted", "Always re-verify slurry flow after filter changes"),
        ("FB004", "H093", "Generator calibration was within limit; root cause unclear",
         "Needs improvement", "Include the latest maintenance record in evidence"),
    ], columns=["feedback_id", "incident_id", "feedback_text", "outcome", "lesson_learned"])
    sheets["equipment_master"] = pd.DataFrame(
        [(e[0], e[1], e[2], e[3], e[4], e[5], e[6], e[7], "Active", e[8], e[9]) for e in EQUIPMENT],
        columns=["equipment_id", "equipment_name", "tool_type", "line", "bay", "vendor",
                 "model", "install_year", "status", "process_area", "primary_engineer_id"])
    sheets["escalation_rules"] = pd.DataFrame([
        ("R001", "downtime_minutes > 30", "Senior Equipment Engineer", "Long downtime needs senior attention"),
        ("R002", "same_alarm_same_equipment_within_7_days >= 2", "Engineering Manager", "Repeat within a week suggests the last fix did not hold"),
        ("R003", "severity == High", "Process Engineer", "High severity alarms can affect product quality"),
        ("R004", "same_alarm_same_equipment_within_30_days > 3", "Vendor Support", "Frequent repeats need vendor input"),
        ("R005", "affected_lot is not null", "Manufacturing Supervisor", "A production lot is on hold"),
    ], columns=["rule_id", "condition", "escalation_target", "rationale"])
    sheets["incident_history"] = build_history()
    sheets["lot_wip"] = build_lots()
    sheets["maintenance_records"] = build_maintenance()
    sheets["sensor_readings"] = build_sensors()
    sheets["sop_knowledge_base"] = pd.DataFrame(
        [(f"SOP{i:03d}", a[0], a[4], a[2], "; ".join(a[5]), f"REV-{rng.randint(1, 4)}",
          rand_time("2026-01-10", "2026-07-30").strftime("%Y-%m-%d"))
         for i, a in enumerate(ALARMS, start=1)],
        columns=["sop_id", "alarm_code", "tool_type", "title", "troubleshooting_steps",
                 "revision", "last_updated"])
    sheets["test_cases"] = pd.DataFrame([
        ("TC001", "Etcher-07 shows RF Power Fluctuation since 09:40. Down about 50 minutes. "
                  "Lot LOT2104 on the tool. Operator says this alarm came up twice last week.",
         "Retrieve EQ001, RFP110, H091-H093 and SOP001; escalate on R001-R005."),
        ("TC002", "CMP-04 slurry warning. Down 22 minutes. Lot LOT2107.",
         "Infer SLF140 from the wording; flag the one earlier repeat (H094); notify only (R005)."),
        ("TC003", "CVD-02 precursor flow below setpoint, MFC reading low. Downtime 38 min.",
         "Resolve PFD210; escalate on downtime and severity (R001, R003) and notify R005."),
        ("TC004", "Litho-03 overlay out of spec on lot LOT2112, down 14 min.",
         "Low severity: notify only (R005), no escalation; follow SOP009."),
        ("TC005", "Unknown tool OMEGA-12 shows alarm QQ404.",
         "Equipment not found: ask the user to verify; invent nothing."),
    ], columns=["test_case_id", "input_text", "expected_behaviour"])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUT) as writer:
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=name, index=False)
    print(f"wrote {OUT} ({len(sheets)} sheets)")


if __name__ == "__main__":
    main()
