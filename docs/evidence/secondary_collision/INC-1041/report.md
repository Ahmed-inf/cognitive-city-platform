# INC-1041: Multi-vehicle collision

**Location:** Intersection A - King Fahd Rd / King Abdullah Rd  
**Severity:** High  
**Confidence:** 100% (High)  
**Status:** active

Confirmed High-severity 3-vehicle collision at Intersection A (King Fahd Rd / King Abdullah Rd, INT-A) with 100% confidence, suspected casualties (neck pain), occupants standing on the roadway, and 4 lanes blocked causing heavy stopped congestion. Recommend immediate dispatch of Red Crescent and Traffic Police, notification of Traffic Management and the COC Duty Officer, pre-approved lane diversions, observe-only drone monitoring, and duty-officer-approved Level 2 escalation. Alerted at once: Saudi Red Crescent (997), Traffic Police (993). Notified: Traffic Management Centre, COC duty officer. Approved in an earlier run: diversion, escalation broadcast.

## Why this severity
- KB-02 §10.2: multi vehicle collision is High by default
- KB-02 §10.2: collision with suspected casualties
- KB-02 §10.2: collision with 4 lanes blocked
- Planner: Rule-based minimum severity is High per KB-05 §5.1 and KB-02 §10.2 because the incident is a confirmed multi-vehicle collision involving 3 vehicles, suspected casualties (one driver reporting neck pain), and 4 lanes blocked, with no fire, smoke, or trapped persons reported to warrant Critical.

## Evidence
| Time (AST) | Source | Read by | Observation | Relation |
|---|---|---|---|---|
| 11:41:38 | camera:cam-int-a-01 | rule | Two vehicles stopped in contact after one braked hard (track 14 decelerated from 1.3 to 0 box-heights/s) | direct |
| 11:42:03 | dispatch:cad-997 | llm_text | Two cars crashed in the King Fahd / King Abdullah intersection, blocking northbound lanes, with one driver rep | direct |
| 11:50:47 | drone:drone-tello-01 | llm_vision | A multi-vehicle collision scene is visible in the center of the intersection, with several passenger vehicles  | direct |

Confidence 100%: log-odds evidence fusion with documented source reliabilities (KB-02 §12). Contributions (log-odds): camera:cam-int-a-01 direct +2.23, dispatch:cad-997 direct +2.77, drone:drone-tello-01 direct +3.58

Investigation tools used: nearby_events, traffic_flow, weather

## Recommended actions
| # | Action | Responder | Status | Policy |
|---|---|---|---|---|
| 1 | Dispatch Saudi Red Crescent Authority (997) from Red Crescent Station - Al Olaya (4.6 km) approaching from the north-west via Al Takhassusi St to Intersection A (King Fahd Rd / King Abdullah Rd, INT-A) for EMS triage and transport to Olaya Medical Complex (3.0 km); alert includes 3 vehicles involved, suspected casualty with neck pain, people on roadway, no fire or smoke, and Traffic Police responding. | Saudi Red Crescent (997) | sent in an earlier run | KB-01 §4.1, KB-02 §5.1, KB-04 §3.1 |
| 2 | Dispatch Traffic Police (993) from Traffic Police - North Sector (2.1 km) approaching from the north-west via Al Takhassusi St to Intersection A (King Fahd Rd / King Abdullah Rd, INT-A) to secure the 3-vehicle collision scene across 4 blocked lanes, clear pedestrians from the roadway, and coordinate with Red Crescent. | Traffic Police (993) | sent in an earlier run | KB-01 §4.1, KB-02 §5.1, KB-04 §3.1 |
| 3 | Notify Traffic Management Centre of High-severity 3-vehicle collision INC-1041 blocking 4 lanes at Intersection A (King Fahd Rd / King Abdullah Rd, INT-A) with heavy stopped congestion at cam-int-a-01 to adjust traffic signals and manage corridor flow. | Traffic Management Centre | sent | KB-01 §4.1 |
| 4 | Recommend duty-officer approval to activate pre-approved diversions at INT-A for 4 blocked lanes: divert Northbound King Fahd Rd early at Al Takhassusi St north to Northern Ring Rd, Eastbound King Abdullah Rd via Olaya St northbound to Imam Saud bin Abdulaziz Rd, Westbound King Abdullah Rd via Al Takhassusi St southbound, and divert heavy vehicles over 3.5 tonnes at the previous major interchange. | Traffic Management Centre | approved in an earlier run; not sent again | KB-01 §10.1, KB-01 §10.2, KB-01 §11.4 |
| 5 | Notify the COC Duty Officer within 2 minutes of High-severity classification for INC-1041 at Intersection A (King Fahd Rd / King Abdullah Rd, INT-A) with 100% (High) confidence, summary of 3 vehicles, suspected casualties, 4 lanes blocked, and recommended actions for approval and recording. | COC duty officer | sent | KB-02 §2.2, KB-02 §4.1, KB-02 §5.1, KB-02 §5.2 |
| 6 | Recommend Level 2 (City) escalation broadcast upon COC Duty Officer confirmation, activating a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent, and Civil Defense for INC-1041 at Intersection A (King Fahd Rd / King Abdullah Rd, INT-A) and recording the approving officer. | COC duty officer | approved in an earlier run; not sent again | KB-02 §3.3, KB-02 §5.1, KB-04 §4.2 |

## Duty officer decision
not_required by -

## Messages sent
**Traffic Management Centre** (automatic, notification)

> الحادث INC-1041 تصادم متعدد المركبات. الخطورة عالية، الثقة عالية (100%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعلومات: تورط 3 مركبات، إصابات محتملة، أشخاص على الطريق، إغلاق 4 مسارات وازدحام شديد متوقف عند cam-int-a-01. التوجه: الحذر من المسارات المغلقة والمشاة. الجهات الأخرى المستجيبة: الهلال الأحمر، المرور. الإجراء المطلوب: تعديل الإشارات المرورية وإدارة انسيابية المحور.
>
> INC-1041 Multi-vehicle collision. Severity High, confidence High (100%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 3 vehicles involved, possible injuries, occupants on roadway, 4 lanes blocked, heavy stopped congestion at cam-int-a-01. Approach: exercise caution near blocked lanes and pedestrians. Other agencies responding: Red Crescent, Traffic Police. Action requested: adjust traffic signals and manage corridor flow.

**COC duty officer** (automatic, notification)

> الحادث INC-1041 تصادم متعدد المركبات. الخطورة عالية، الثقة عالية (100%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعلومات: تورط 3 مركبات، إصابات محتملة، أشخاص على الطريق، إغلاق 4 مسارات وازدحام شديد متوقف. التوجه: التنسيق عن بُعد ومراقبة مداخل المحور. الجهات الأخرى المستجيبة: الهلال الأحمر، المرور. الإجراء المطلوب: تسجيل التصنيف عالي الخطورة خلال دقيقتين ومراجعة التحويلات المقترحة والمراقبة بالدرون والتصعيد للمستوى 2.
>
> INC-1041 Multi-vehicle collision. Severity High, confidence High (100%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 3 vehicles involved, possible injuries, occupants on roadway, 4 lanes blocked with heavy stopped congestion. Approach: coordinate remotely and monitor corridor access. Other agencies responding: Red Crescent, Traffic Police. Action requested: log High-severity classification within 2 minutes and review recommended diversions, drone observation, and Level 2 escalation.

## Drafts not sent
- Traffic Management Centre (notification): approved in an earlier run; not sent again
- COC duty officer (escalation broadcast): approved in an earlier run; not sent again

## Supporting sources
- **KB-01 §4.1** KB-01 Traffic Incident Response Procedures > 4. Mandatory responders by incident type: "**Multi-vehicle collision**: dispatch Saudi Red Crescent Authority (emergency medical services, 997), Traffic Police (993) and notify the Traffic Management Cen..."
- **KB-02 §5.1** KB-02 Emergency Escalation Guide > 5. Duty-officer approval: "Escalations at High severity or above require confirmation by the COC duty officer before the escalation notification is broadcast to partner agencies. Life-sav..."
- **KB-04 §3.1** KB-04 Responder and Public Messaging Standard > 3. Responder alerts: "A responder alert contains, in this order:
- incident identifier and type;
- severity and confidence band;
- location: name, road and direction, and coordinates..."
- **KB-01 §10.1** KB-01 Traffic Incident Response Procedures > 10. When diversion is required: "A diversion plan shall be activated when two or more lanes in one direction are blocked, regardless of incident type...."
- **KB-01 §10.2** KB-01 Traffic Incident Response Procedures > 10. When diversion is required: "A diversion plan shall be activated for any collision, vehicle fire or road obstruction classified High or Critical under KB-02...."
- **KB-01 §11.4** KB-01 Traffic Incident Response Procedures > 11. Choosing the diversion route: "Heavy vehicles (more than 3.5 tonnes) shall be diverted at the previous major interchange, not at the last exit before the scene...."
- **KB-02 §2.2** KB-02 Emergency Escalation Guide > 2. Notification rules: "**High severity and above**: the COC duty officer must always be notified, regardless of the incident type. The notification shall include the recommended actio..."
- **KB-02 §4.1** KB-02 Emergency Escalation Guide > 4. Timelines: "Notification of the COC duty officer for High severity: within 2 minutes of classification...."
- **KB-02 §5.2** KB-02 Emergency Escalation Guide > 5. Duty-officer approval: "The duty officer may approve, modify (for example change severity) or reject the recommended escalation. The decision, the officer's identity and a short justif..."
- **KB-02 §3.3** KB-02 Emergency Escalation Guide > 3. Escalation levels: "**Level 2 - City**: the COC activates a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent and Civil Defense. Applies to Hig..."
- **KB-04 §4.2** KB-04 Responder and Public Messaging Standard > 4. Escalation notices: "An escalation notice at High severity or above is broadcast to partner agencies only after duty-officer approval (KB-02 section 5.1). The notice records the app..."
- **KB-02 §10.2** KB-02 Emergency Escalation Guide > 10. Severity criteria > 10.2 High: "An incident is High, unless it is Critical, when any of the following holds:
- The incident type is a multi-vehicle collision, a vehicle fire, or a pedestrian s..."

_Language model: 6 calls (0 failed), 71.4 s in total, models gemini-4-hydrogen; policy check passed on attempt 1._