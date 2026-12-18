# Automated Decision Support Policy for the City Operations Centre

Document ID: KB-05 | Version 2.0 | Owner: City Operations Centre, Governance (synthetic) | Classification: Internal

> SYNTHETIC DOCUMENT. Written for the Cognitive City prototype. It does not describe real procedures of any Saudi authority. It is informed by the general principles of the national AI ethics guidance but does not quote or represent it.

## 1. Purpose

1.1 This policy governs the use of automated decision support, including video analytics, sensor analytics and language-model agents, in the City Operations Centre. It defines what such systems may do on their own, what requires a human, and what must be recorded.

1.2 The policy applies to every component that classifies incidents, assesses severity, recommends actions or drafts messages.

## 2. Principles

2.1 **Human authority.** Automated systems recommend; people decide. Any action that commits resources beyond life-saving dispatch, broadcasts to partner agencies, closes roads or informs the public requires the approvals defined in KB-02 section 5 and KB-01 section 12.

2.2 **Grounded recommendations.** Every recommended action shall cite the policy clause that requires or permits it. A recommendation without a valid citation is not shown to the operator as a recommendation.

2.3 **Evidence before conclusions.** Classification and severity rest on the evidence from sources (cameras, sensors, calls, reports, drones), and the record shows which evidence supported and which contradicted the conclusion.

2.4 **Honest uncertainty.** Confidence is computed from the evidence by a documented method (KB-02 section 12). The self-reported certainty of a language model is not used as confidence.

2.5 **Data stays local.** Video is processed at the edge where it is captured. Only events, counts and selected keyframes travel to the operations centre.

## 3. What automated systems may do without approval

3.1 Detect and report events from cameras, sensors and drones.

3.2 Group events into incidents using the corroboration rule of KB-01 section 2.3.

3.3 Propose incident type, severity and response actions.

3.4 Dispatch the life-saving responders required by KB-01 section 4 (Red Crescent, Civil Defense, Traffic Police) immediately, because KB-02 section 5.1 forbids delaying them for approval.

3.5 Notify the COC duty officer and draft escalation notices and public advisories for approval.

## 4. What always requires a human decision (duty-officer approval)

4.1 Broadcasting an escalation at High severity or above to partner agencies (KB-02 section 5.1).

4.2 Activating a diversion or road closure, and publishing public advisories about it.

4.3 Launching a drone (KB-03 section 10.5).

4.4 Downgrading an incident's severity (KB-02 section 13.1).

4.5 Closing an incident.

## 5. Severity safeguards

5.1 The minimum severity for an incident is computed by fixed rules from the criteria in KB-02 section 10. An automated recommendation may set a higher severity with a stated reason but may never set a lower one.

5.2 When the automated assessment and the rule-based minimum disagree, the higher level applies (precautionary principle, KB-02 section 8.2).

## 6. Validation of recommendations

6.1 Before a recommendation reaches the operator it is checked automatically: the output is complete and well-formed; every action cites a policy passage that was actually retrieved for this incident; the mandatory responders for the incident type and severity are present (KB-01 section 4, KB-02 section 2, KB-03 section 4).

6.2 A recommendation that fails the check is regenerated with the list of problems, at most twice. If it still fails, it is shown to the operator flagged "manual review required" together with the problems found.

## 7. Degraded operation

7.1 If the language-model service is unavailable, incidents are still created, classified from the detection rules and the severity matrix, and given a confidence from the evidence formula. They are flagged "manual review required". Life-saving dispatch rules apply unchanged.

7.2 Degraded operation is visible on the operator console at all times while it lasts.

## 8. Audit trail

8.1 For every incident the system records: each event received; each step of the automated workflow with its inputs and outputs; each language-model call (model, time, duration, and the structured answer); each policy passage retrieved; each human decision with the officer's identity and justification.

8.2 The audit trail is retained with the incident record for at least one year and is available to the governance team for review.

## 9. Review

9.1 The governance team reviews a sample of incidents each month, comparing automated recommendations with the final human decisions, and reports disagreement rates by incident type.

9.2 A drop in agreement, or any case where a missing mandatory responder reached the operator, is investigated within five working days.
