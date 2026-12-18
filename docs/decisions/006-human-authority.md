# 006. People approve what affects the public; nothing life-saving waits for them

**Status:** accepted (day 2; refined days 3 and 4)

## Context
An automated system recommending road closures and escalations to a city must leave authority with a named person, without slowing down an ambulance. KB-05 lists what always needs a human decision; KB-02 §5 sets the duty-officer approval and its timeout.

## Decision
| Action | Behaviour |
|---|---|
| Dispatch of ambulance, civil defence, police (KB-01 §4) | Sent at once. Never waits (KB-02 §5.1) |
| Notifications to the duty officer and agencies | Sent at once |
| Escalation broadcast at High or above | Waits for the duty officer; **proceeds after 3 minutes** without an answer and is flagged for review (KB-02 §5.3); status `sent_on_timeout` |
| Diversions, closures, public advisories, drone launch | Wait for a person. No timeout (KB-05 §4) |
| A lower severity or a different incident type after new evidence | Waits for the duty officer as a *reclassification* item; until then the incident keeps its classification. No timeout (KB-05 §4.4, KB-02 §13.1) |

Implementation: the graph pauses with LangGraph `interrupt()`; the console shows the **exact** messages that will be sent and a draft report; the officer approves or rejects each item, with a name and an optional note. Approving a drone verification is the flight confirmation (KB-03 §10.4). When new evidence re-runs the analysis, decisions already made carry over (same action, same agency, same or lower severity). If an approved flight cannot launch (drone busy or offline), the approval stands and the report says the drone was not flown, with the reason.

Day 4 found that a re-analysis could lower an incident from High to a Low false alarm on its own, after a drone found nothing. More evidence may lower the estimate, but only a person may lower the response (KB-05 §4.4). The policy check now holds any downgrade, keeps the standing classification and asks the duty officer to confirm the change. Once confirmed, every agency alerted earlier that the new plan does not need is stood down from a fixed template (KB-04 §8.1, KB-02 §7.2); before, the Red Crescent, Civil Defense and Traffic Police sent to an unconfirmed fire were never told it was a false alarm.

## Consequences
- The brief's example reaches the approval card in about 60 s, with three emergency services already alerted.
- Every decision is in the audit trace with who, when and why.
- A false alarm still ends as a false alarm, one approval later: `docs/evidence/unconfirmed_report/` shows a High vehicle-fire report, a drone flight that finds normal traffic, the officer confirming the reclassification to Low, and the stand-down sent to the agencies alerted at the start.

## Evidence
`docs/evidence/assignment_example/04_approval.png`; `docs/evidence/unconfirmed_report/`; `centre/cognicity/agents/graph.py`, `policy.py`; tests in `test_graph.py` (`test_a_rerun_proposes_a_downgrade_but_only_a_person_applies_it`, `test_an_approved_flight_that_could_not_launch_is_reported_as_not_flown`, `test_a_confirmed_reclassification_stands_down_the_agencies_no_longer_needed`) and `test_api.py`.
