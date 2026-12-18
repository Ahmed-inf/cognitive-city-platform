# Emergency Escalation Guide

Document ID: KB-02 | Version 2.0 | Owner: City Operations Centre (synthetic) | Classification: Internal

> SYNTHETIC DOCUMENT. Written for the Cognitive City prototype. It does not describe real procedures of any Saudi authority.

## 1. Purpose

1.1 This guide defines who must be informed, how quickly, and with whose approval, when an incident in the city exceeds routine handling. It complements the Traffic Incident Response Procedures (KB-01) and uses the severity levels defined in Part B of this guide (sections 8 to 13).

1.2 Escalation means raising an incident to a higher coordination level so that more resources, more agencies, or senior decision-makers become involved. Escalation is different from dispatch: dispatch sends field units, escalation engages command levels.

## 2. Notification rules

2.1 **Low severity**: handled by the responsible agency. The City Operations Centre (COC) receives the incident in its dashboard feed only. No direct notification.

2.2 **High severity and above**: the COC duty officer must always be notified, regardless of the incident type. The notification shall include the recommended actions and the confidence of the incident classification.

2.3 **Medium severity**: the district coordinator of the relevant municipality sub-district is notified. The COC is informed through the dashboard feed.

2.4 **Critical severity**: in addition to 2.2, the COC duty officer notifies the city emergency management director, and the national level is placed on standby.

2.5 **Hazardous materials or toxic smoke**: the environment authority (National Center for Environmental Compliance) is notified at any severity (see KB-03).

## 3. Escalation levels

3.1 **Level 0 - None**: incident handled by agency on-duty staff. Applies to Low severity.

3.2 **Level 1 - District**: district coordinator coordinates local resources. Applies to Medium severity.

3.3 **Level 2 - City**: the COC activates a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent and Civil Defense. Applies to High severity.

3.4 **Level 3 - National**: the city emergency management director requests national resources (additional ambulances, air ambulance, regional Civil Defense units). Applies to Critical severity, mass casualty incidents (five or more casualties) and incidents expected to close a ring road for more than two hours.

## 4. Timelines

4.1 Notification of the COC duty officer for High severity: within 2 minutes of classification.

4.2 Coordination cell active for Level 2: within 10 minutes.

4.3 Director informed for Level 3: within 5 minutes of classification as Critical.

4.4 If classification confidence is Low, notification still happens within the same timelines, but the message shall clearly state that verification is pending.

## 5. Duty-officer approval

5.1 Escalations at High severity or above require confirmation by the COC duty officer before the escalation notification is broadcast to partner agencies. Life-saving dispatch under KB-01 section 4 is never delayed by this approval: the Red Crescent, Civil Defense and Traffic Police dispatch proceeds immediately, while the escalation broadcast waits for confirmation.

5.2 The duty officer may approve, modify (for example change severity) or reject the recommended escalation. The decision, the officer's identity and a short justification are recorded in the incident report.

5.3 If the duty officer does not respond within 3 minutes, the escalation proceeds automatically and the incident is flagged for review.

5.4 Automated recommendation systems may propose escalation but may not broadcast it without the approval defined in 5.1.

## 6. Communication with responders and the public

6.1 Messages to responders shall be short, factual and structured: what, where, how many vehicles or people, hazards, best approach route, and which other agencies are responding.

6.2 Messages are sent in Arabic and English. The Arabic text is authoritative for public messages.

6.3 Public advisories shall not speculate on causes or casualties. They state the location, the expected impact on traffic and the recommended alternative route.

6.4 Channels:
- Red Crescent: dispatch platform priority channel (997).
- Civil Defense: dispatch platform priority channel (998).
- Traffic Police: dispatch platform (993) and radio.
- Traffic Management Centre: internal operations channel.
- City Operations Centre: duty-officer console and phone.
- Environment authority: incident email gateway and phone.
- Public: variable message signs, navigation partners and the city application.

## 7. De-escalation

7.1 The duty officer de-escalates when the hazard is controlled, casualties are transported, and at least one lane per direction is open.

7.2 De-escalation is recorded with the time and the reason, and all notified agencies receive a stand-down message.

# Part B: Incident Severity Classification Matrix

## 8. Severity classification: purpose

8.1 This matrix assigns one of four severity levels (Low, Medium, High, Critical) to every incident. Severity drives the mandatory responders (KB-01), the escalation level and the approval requirement (sections 2 to 5 of this guide), and the diversion decision (KB-01 Part B).

8.2 Severity is assigned on the best available evidence and is re-evaluated whenever new evidence arrives. When evidence is ambiguous between two levels, the higher level applies (precautionary principle).

## 9. Inputs to severity classification

9.1 Incident type, as defined in KB-01 section 2.

9.2 Life-safety indicators: suspected or confirmed casualties, persons trapped, pedestrians involved.

9.3 Hazard indicators: fire, smoke, fuel spillage, toxic gas (carbon monoxide), poor visibility.

9.4 Network impact: number of lanes blocked, road class (ring road, arterial, local), expected duration.

9.5 Environmental readings from roadside sensors: PM2.5, PM10, carbon monoxide (CO) and smoke obscuration.

## 10. Severity criteria

### 10.1 Critical

An incident is Critical when any of the following holds:
- Suspected or confirmed casualties combined with fire or smoke at the scene.
- Carbon monoxide at or above 200 ppm measured at street level.
- Five or more casualties (mass casualty incident).
- Persons trapped in a burning vehicle.

### 10.2 High

An incident is High, unless it is Critical, when any of the following holds:
- The incident type is a multi-vehicle collision, a vehicle fire, or a pedestrian struck by a vehicle. These types are High by default.
- Any collision with fire or smoke, with suspected casualties, or with two or more lanes blocked.
- A dust event with PM10 at or above 600 micrograms per cubic metre, because visibility on high-speed roads falls below safe stopping distance.

### 10.3 Medium

An incident is Medium, unless a higher level applies, when any of the following holds:
- Single-vehicle collision without casualties.
- Road obstruction blocking at least one lane.
- Smoke above the alert threshold (see KB-03 section 3) without traffic impact.
- Dust event with PM10 between 300 and 600 micrograms per cubic metre.
- Non-recurring congestion with a lane blocked or lasting more than 20 minutes.
- A pedestrian on the carriageway without a collision (KB-01 section 4.5).

### 10.4 Low

All other incidents, including recurring peak-hour congestion, congestion caused by planned events with an active traffic plan, and alarms disproven by video verification (false alarms).

## 11. Worked examples

11.1 A camera detects stopped vehicles across three lanes at an intersection, a roadside sensor reports smoke above threshold, and a citizen reports a vehicle accident at the same intersection. Classification: multi-vehicle collision, **High** (10.2, MVC default). If the citizen or the emergency call mentions injured persons and smoke is confirmed, the level becomes **Critical** (10.1).

11.2 Heavy congestion near the stadium 30 minutes after a match, no stopped vehicles, no reports: traffic congestion, **Low** (10.4, planned event).

11.3 A smoke sensor near a construction site exceeds the alert threshold, cameras show free-flowing traffic, and a citizen reports burning waste on the site: hazardous smoke, **Medium** (10.3).

11.4 PM10 above 700 micrograms per cubic metre at three sensors across the north of the city with visibility below 1 km: dust storm, **High** (10.2).

## 12. Classification confidence

12.1 Every classification carries a confidence value between 0 and 100%. Confidence expresses the probability that the incident type is correct given the evidence. It must come from calibrated evidence fusion, not from the self-reported certainty of a language model.

12.2 Confidence bands: High (85% or more), Medium (60% to 84%), Low (below 60%).

12.3 Severity is not reduced because of low confidence. A Low-confidence High-severity incident is handled as High with a verification request (drone or camera) in parallel (see KB-01 section 3.4).

## 13. Severity re-classification

13.1 Severity is re-evaluated on each new corroborating or conflicting event. Upgrades are applied immediately. Downgrades require verification by video or by a field unit.
