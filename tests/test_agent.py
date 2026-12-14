"""Sample tests: the five test cases (TC001-TC005) in the dataset's test_cases sheet,
plus guardrail tests for the safety net and the clarification paths.

Each test feeds a fake loop (a canned model report + tool trace built from the
real tools) so the checks exercise the agent's own logic — verdict routing,
report assembly, cross-check, clarification — without calling the live model.

The canned reports are minimal cross_check-clean reports: every triggered
rule with its contact email, plus the incident's own facts. They double as
documentation of what the cross-check requires.

The final section pins the safety net and the clarification routing: the
cross-check must flag a report that omits a triggered rule (with the exact
corrective line), the reflection pass must repair it, and a reply in the
not-found template must route to clarification.
"""

from src.agent import cross_check, follow_up, investigate
from src.llm_client import execute_tool
from src.tools import check_escalation


def _eq_step(identifier):
    payload = execute_tool("get_equipment_details", {"identifier": identifier})
    return {"tool": "get_equipment_details", "args": {"identifier": identifier},
            "ok": True, "payload": payload}


def _esc_step(**facts):
    # The model calls check_escalation inside the loop; this step keeps the
    # fake trace realistic. The authoritative verdict is recomputed by code
    # from the locked incident record, so this step drives no assertion.
    payload = execute_tool("check_escalation", facts)
    return {"tool": "check_escalation", "args": facts, "ok": True, "payload": payload}


def _loop(report, trace):
    return lambda system, user: (report, trace)


def _triggered(result):
    return {c.rule_id for c in result.escalation.rule_checks if c.triggered}


# --- The five test cases in the dataset ------------------------------------


def test_tc001_full_escalation():
    trace = [_eq_step("Etcher-07"),
             _esc_step(equipment_id="EQ001", alarm_code="RFP110",
                       incident_timestamp="2026-09-15 09:40",
                       downtime_minutes=52, affected_lot="LOT2104")]
    report = ("# Incident Report INC001 — RFP110 on EQ001, lot LOT2104. "
              "R001 kevin.goh@example.com; R002 rachel.teo@example.com; "
              "R003 hannah.lim@example.com; R004 vendor.support@example.com; "
              "R005 aisha.karim@example.com. History H091, H092, H093. SOP001.")
    r = investigate("Etcher-07 shows RF Power Fluctuation...",
                    loop_fn=_loop(report, trace))
    assert r.status == "report"
    assert r.escalation.incident_timestamp.startswith("2026-09-15 09:40")
    assert _triggered(r) == {"R001", "R002", "R003", "R004", "R005"}
    assert r.escalation.requires_escalation
    assert r.cross_check_issues == []


def test_tc002_infer_alarm_no_over_escalation():
    trace = [_eq_step("CMP-04"),
             _esc_step(equipment_id="EQ002", alarm_code="SLF140",
                       incident_timestamp="2026-09-15 11:05",
                       downtime_minutes=22, affected_lot="LOT2107")]
    report = ("# Incident Report INC002 — SLF140 (Slurry Flow Low) on EQ002, "
              "lot LOT2107. R005 notify aisha.karim@example.com. Earlier: H094. SOP004.")
    r = investigate("CMP-04 slurry warning...", loop_fn=_loop(report, trace))
    assert r.status == "report"
    assert r.escalation.alarm_code == "SLF140"
    assert r.escalation.incident_timestamp.startswith("2026-09-15 11:05")
    assert _triggered(r) == {"R005"}
    assert not r.escalation.requires_escalation
    assert r.cross_check_issues == []


def test_tc003_escalate_severity_and_downtime():
    trace = [_eq_step("CVD-02"),
             _esc_step(equipment_id="EQ003", alarm_code="PFD210",
                       incident_timestamp="2026-09-15 12:20",
                       downtime_minutes=38, affected_lot="LOT2110")]
    report = ("# Incident Report INC003 — PFD210 on EQ003, lot LOT2110. "
              "R001 kevin.goh@example.com; R003 hannah.lim@example.com; "
              "R005 aisha.karim@example.com. SOP007.")
    r = investigate("CVD-02 precursor flow below setpoint...", loop_fn=_loop(report, trace))
    assert r.status == "report"
    assert r.escalation.alarm_code == "PFD210"
    assert _triggered(r) == {"R001", "R003", "R005"}
    assert r.escalation.requires_escalation
    assert r.cross_check_issues == []


def test_tc004_avoid_over_escalation():
    trace = [_eq_step("Litho-03"),
             _esc_step(equipment_id="EQ004", alarm_code="OVD310",
                       incident_timestamp="2026-09-15 13:50",
                       downtime_minutes=14, affected_lot="LOT2112")]
    report = ("# Incident Report INC004 — OVD310 (Low severity) on EQ004, "
              "lot LOT2112. R005 notify aisha.karim@example.com. SOP009.")
    r = investigate("Litho-03 overlay out of spec...", loop_fn=_loop(report, trace))
    assert r.status == "report"
    assert _triggered(r) == {"R005"}
    assert not r.escalation.requires_escalation
    assert r.cross_check_issues == []


def test_tc005_missing_equipment_clarifies():
    trace = [_eq_step("OMEGA-12")]
    report = "Equipment 'OMEGA-12' is not in the master list; please verify the name."
    r = investigate("Unknown tool OMEGA-12 has alarm QQ404.",
                    loop_fn=_loop(report, trace))
    assert r.status == "needs_clarification"
    assert "OMEGA-12" in r.clarification


def test_no_rule_triggered_reports_none():
    """INC005: Medium severity, 25 minutes, no lot, no repeat. Nothing
    triggers, so the Escalation List is "None" and nothing is escalated."""
    trace = [_eq_step("Implant-02"),
             _esc_step(equipment_id="EQ005", alarm_code="BMC410",
                       incident_timestamp="2026-09-15 14:30",
                       downtime_minutes=25, affected_lot="")]
    report = ("# Incident Report INC005 — BMC410 (Beam Current Low) on EQ005. "
              "Escalation List: None. SOP011.")
    r = investigate("Implant-02 beam current low, tool down 25 minutes.",
                    loop_fn=_loop(report, trace))
    assert r.status == "report"
    assert _triggered(r) == set()
    assert not r.escalation.requires_escalation
    assert r.cross_check_issues == []


def test_severity_alone_escalates_without_lot():
    """INC006: short downtime and no lot, but a High severity alarm.
    Severity alone is enough to escalate (R003); nothing else triggers."""
    trace = [_eq_step("PVD-05"),
             _esc_step(equipment_id="EQ006", alarm_code="ARC520",
                       incident_timestamp="2026-09-15 15:15",
                       downtime_minutes=9, affected_lot="")]
    report = ("# Incident Report INC006 — ARC520 (Arc Count High) on EQ006. "
              "R003 hannah.lim@example.com. SOP012.")
    r = investigate("PVD-05 arc count high.", loop_fn=_loop(report, trace))
    assert r.status == "report"
    assert _triggered(r) == {"R003"}
    assert r.escalation.requires_escalation
    assert r.cross_check_issues == []


# --- Guardrail: the safety net itself --------------------------------------


def test_cross_check_flags_missing_triggered_rule_with_exact_fix():
    """A report omitting a triggered rule must be flagged, and the issue text
    must carry the exact corrective line (so reflection can apply it)."""
    verdict = check_escalation(equipment_id="EQ004", alarm_code="OVD310",
                               incident_timestamp="2026-09-15 13:50",
                               downtime_minutes=14, affected_lot="LOT2112")
    incident = {"incident_id": "INC004", "alarm_code": "OVD310",
                "affected_lot": "LOT2112"}
    bad = ("# Incident Report INC004 — OVD310 on EQ004, lot LOT2112. "
           "Escalation List: None.")
    issues = cross_check(bad, verdict, incident)
    assert any("R005" in i for i in issues)
    joined = " ".join(issues)
    assert "Aisha Karim" in joined and "aisha.karim@example.com" in joined


def test_cross_check_flags_uncited_prior_in_30_day_window():
    """The 30-day count for INC001 includes H093 (18 days earlier). A report
    that cites only last week's two cases must be flagged by id."""
    verdict = check_escalation(equipment_id="EQ001", alarm_code="RFP110",
                               incident_timestamp="2026-09-15 09:40",
                               downtime_minutes=52, affected_lot="LOT2104")
    assert verdict.prior_30d_ids == ["H092", "H091", "H093"]
    incident = {"incident_id": "INC001", "alarm_code": "RFP110",
                "affected_lot": "LOT2104"}
    report = ("# Incident Report INC001 — RFP110 on EQ001, lot LOT2104. "
              "R001 kevin.goh@example.com; R002 rachel.teo@example.com; "
              "R003 hannah.lim@example.com; R004 vendor.support@example.com; "
              "R005 aisha.karim@example.com. History H091, H092. SOP001.")
    issues = cross_check(report, verdict, incident)
    assert len(issues) == 1 and "H093" in issues[0]


def test_reflection_repairs_flagged_report():
    """When the cross-check flags the first report, the reflection pass runs
    once with the issues in its prompt, and the fixed report is adopted."""
    trace = [_eq_step("Litho-03"),
             _esc_step(equipment_id="EQ004", alarm_code="OVD310",
                       incident_timestamp="2026-09-15 13:50",
                       downtime_minutes=14, affected_lot="LOT2112")]
    bad = ("# Incident Report INC004 — OVD310 on EQ004, lot LOT2112. "
           "Escalation List: None.")
    good = ("# Incident Report INC004 — OVD310 on EQ004, lot LOT2112. "
            "R005 Manufacturing Supervisor (Aisha Karim, ENG009, "
            "aisha.karim@example.com).")
    calls = []

    def loop(system, user):
        calls.append(system)
        return (bad, list(trace)) if len(calls) == 1 else (good, [])

    history = []
    r = investigate("Litho-03 overlay out of spec...", loop_fn=loop, history=history)
    assert len(calls) == 2                 # reflection ran exactly once
    assert "R005" in calls[1]              # the fix prompt named the issue
    assert "Aisha Karim" in r.report          # the repaired report was adopted
    assert r.cross_check_issues == []
    assert "Aisha Karim" in history[-1].parts[0].text   # final report entered the session


def test_summary_reply_routes_to_clarification_even_with_locked_incident():
    """A reply in the not-found template is a clarification even when the
    equipment lookup succeeded and an incident was locked."""
    trace = [_eq_step("Etcher-07")]   # equipment found, incident locked
    report = ("## Summary — what could not be found.\n"
              "Alarm ZZ900 is not a known alarm code.\n"
              "## Recommendation — ask the user to verify the alarm code.")
    r = investigate("Etcher-07 reports alarm ZZ900.", loop_fn=_loop(report, trace))
    assert r.status == "needs_clarification"
    assert "ZZ900" in r.clarification


def test_minimal_input_recovers_from_record():
    trace = [_eq_step("Etcher-07")]
    report = ("# Incident Report INC001 — RFP110 on EQ001, lot LOT2104. "
              "R001 kevin.goh@example.com; R002 rachel.teo@example.com; "
              "R003 hannah.lim@example.com; R004 vendor.support@example.com; "
              "R005 aisha.karim@example.com. H091 H092 H093. SOP001.")
    r = investigate("Etcher-07 is down.", loop_fn=_loop(report, trace))
    assert r.status == "report"
    assert _triggered(r) == {"R001", "R002", "R003", "R004", "R005"}
    assert r.cross_check_issues == []


def test_follow_up_scans_answer_for_fabricated_ids():
    ok, issues = follow_up("what fixed it?", history=[],
                           loop_fn=lambda s, u: ("H091 was fixed by re-seating the RF cable connector.", []))
    assert issues == []
    bad, issues = follow_up("what fixed it?", history=[],
                            loop_fn=lambda s, u: ("See incident H999 for details.", []))
    assert issues and "H999" in issues[0]


def test_cross_check_flags_fabricated_engineer_id():
    verdict = check_escalation(equipment_id="EQ004", alarm_code="OVD310",
                               incident_timestamp="2026-09-15 13:50",
                               downtime_minutes=14, affected_lot="LOT2112")
    incident = {"incident_id": "INC004", "alarm_code": "OVD310",
                "affected_lot": "LOT2112"}
    bad = ("# Incident Report INC004 — OVD310 on EQ004, lot LOT2112. "
           "R005 Manufacturing Supervisor (Aisha Karim, ENG999, aisha.karim@example.com).")
    assert any("ENG999" in i for i in cross_check(bad, verdict, incident))


def test_known_equipment_without_incident_clarifies():
    trace = [_eq_step("Diffusion-01")]   # exists in master, no open incident
    report = ("## Summary — what could not be found.\n"
              "Diffusion-01 (EQ007) has no open incident on record.\n"
              "## Recommendation — provide the incident details to investigate.")
    r = investigate("Diffusion-01 furnace making a clicking noise.", loop_fn=_loop(report, trace))
    assert r.status == "needs_clarification"
    assert "EQ007" in r.clarification