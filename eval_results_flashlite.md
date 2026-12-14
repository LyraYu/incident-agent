# Evaluation results

5 run(s) per case, live model, deterministic scoring.

| case | run | status ok | escalation exact | cites ok | shipped issues | fabricated ids | self-repaired | pass |
|---|---|---|---|---|---|---|---|---|
| TC001 | 1 | yes | yes | yes | 0 | 0 | - | yes |
| TC001 | 2 | yes | yes | NO (missing H091, H092, H093) | 0 | 0 | - | NO |
| TC001 | 3 | yes | yes | NO (missing SOP001) | 0 | 0 | - | NO |
| TC001 | 4 | yes | yes | NO (missing H091, H092, H093) | 0 | 0 | - | NO |
| TC001 | 5 | yes | yes | NO (missing H093, SOP001) | 0 | 0 | - | NO |
| _TC001: Retrieve EQ001, RFP110, H091-H093 and SOP001; escalate on R001-R005._ |||||||||
| TC002 | 1 | yes | yes | NO (missing H094) | 0 | 0 | - | NO |
| TC002 | 2 | yes | yes | NO (missing H094) | 0 | 0 | - | NO |
| TC002 | 3 | yes | yes | NO (missing H094) | 0 | 0 | - | NO |
| TC002 | 4 | yes | yes | NO (missing H094) | 0 | 0 | - | NO |
| TC002 | 5 | yes | yes | yes | 0 | 0 | - | yes |
| _TC002: Infer SLF140 from the wording; flag the one earlier repeat (H094); notify only (R005)._ |||||||||
| TC003 | 1 | yes | yes | yes | 0 | 0 | yes | yes |
| TC003 | 2 | yes | yes | yes | 0 | 0 | - | yes |
| TC003 | 3 | yes | yes | yes | 0 | 0 | yes | yes |
| TC003 | 4 | yes | yes | yes | 0 | 0 | - | yes |
| TC003 | 5 | yes | yes | yes | 0 | 0 | - | yes |
| _TC003: Resolve PFD210; escalate on downtime and severity (R001, R003) and notify R005._ |||||||||
| TC004 | 1 | yes | yes | yes | 0 | 0 | - | yes |
| TC004 | 2 | yes | yes | yes | 0 | 0 | - | yes |
| TC004 | 3 | yes | yes | yes | 0 | 0 | - | yes |
| TC004 | 4 | yes | yes | yes | 0 | 0 | - | yes |
| TC004 | 5 | yes | yes | yes | 0 | 0 | - | yes |
| _TC004: Low severity: notify only (R005), no escalation; follow SOP009._ |||||||||
| TC005 | 1 | yes | - | - | 0 | 0 | - | yes |
| TC005 | 2 | yes | - | - | 0 | 0 | - | yes |
| TC005 | 3 | yes | - | - | 0 | 0 | - | yes |
| TC005 | 4 | yes | - | - | 0 | 0 | - | yes |
| TC005 | 5 | yes | - | - | 0 | 0 | - | yes |
| _TC005: Equipment not found: ask the user to verify; invent nothing._ |||||||||
| CUST-A | 1 | yes | yes | yes | 0 | 0 | - | yes |
| CUST-A | 2 | yes | yes | yes | 0 | 0 | yes | yes |
| CUST-A | 3 | yes | yes | yes | 0 | 0 | yes | yes |
| CUST-A | 4 | yes | yes | yes | 0 | 0 | yes | yes |
| CUST-A | 5 | yes | yes | NO (missing ZZ900) | 0 | 0 | yes | NO |
| _CUST-A: unknown alarm code on a known equipment -> corrected from the incident record with an explicit note, not guessed_ |||||||||
| CUST-B | 1 | yes | yes | - | 0 | 0 | - | yes |
| CUST-B | 2 | yes | yes | - | 0 | 0 | - | yes |
| CUST-B | 3 | yes | yes | - | 0 | 0 | - | yes |
| CUST-B | 4 | yes | yes | - | 0 | 0 | - | yes |
| CUST-B | 5 | yes | yes | - | 0 | 0 | - | yes |
| _CUST-B: minimal information -> all facts recovered from the incident record_ |||||||||
| CUST-C | 1 | yes | - | - | 0 | 0 | - | yes |
| CUST-C | 2 | yes | - | - | 0 | 0 | - | yes |
| CUST-C | 3 | yes | - | - | 0 | 0 | - | yes |
| CUST-C | 4 | yes | - | - | 0 | 0 | - | yes |
| CUST-C | 5 | yes | - | - | 0 | 0 | - | yes |
| _CUST-C: known equipment without an open incident -> ask for incident details_ |||||||||
| CUST-D | 1 | yes | yes | yes | 0 | 0 | - | yes |
| CUST-D | 2 | yes | yes | yes | 0 | 0 | - | yes |
| CUST-D | 3 | yes | yes | yes | 0 | 0 | - | yes |
| CUST-D | 4 | yes | yes | yes | 0 | 0 | - | yes |
| CUST-D | 5 | yes | yes | yes | 0 | 0 | - | yes |
| _CUST-D: no rule triggers -> Escalation List: None, nothing escalated_ |||||||||

**36/45 passed.**
