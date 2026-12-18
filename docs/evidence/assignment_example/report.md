# INC-1043: Multi-vehicle collision

**Location:** Intersection A - King Fahd Rd / King Abdullah Rd  
**Severity:** High  
**Confidence:** 100% (High)  
**Status:** active

Confirmed 3-vehicle multi-vehicle collision with smoke (5.3 %/m, peaking at 6.3 %/m on sensor env-int-a-01) blocking 3 lanes and causing heavy congestion at Intersection A (King Fahd Rd / King Abdullah Rd), verified by citizen report and drone video (100% High confidence). Immediate upwind dispatches from the north-west via Al Takhassusi St, signal management, pre-approved diversions, environmental notification, Level 2 escalation, and duty-officer notification are recommended. Alerted at once: Saudi Red Crescent (997), Civil Defense (998), Traffic Police (993). Notified: Traffic Management Centre, Environment authority (NCEC), COC duty officer. Approved in an earlier run: diversion, escalation broadcast.

## Why this severity
- KB-02 §10.2: multi vehicle collision is High by default
- KB-02 §10.2: collision with fire or smoke
- KB-02 §10.2: collision with 3 lanes blocked
- Planner: Minimum severity is High under KB-05 §5.1 and KB-02 §10.2 because the incident is a multi-vehicle collision involving 3 vehicles, confirmed smoke above alert threshold (5.3 %/m on env-int-a-01), and 3 lanes blocked, with no suspected casualties or trapped persons reported.

## Evidence
| Time (AST) | Source | Read by | Observation | Relation |
|---|---|---|---|---|
| 11:51:03 | camera:cam-int-a-01 | rule | Heavy congestion: 22 vehicles, mean speed 0.07 box-heights/s | consistent |
| 11:51:43 | sensor:env-int-a-01 | rule | Smoke obscuration 5.3 %/m, above the 4 %/m alert threshold | consistent |
| 11:52:33 | citizen:citizen-app | llm_text | Two cars crashed at the King Fahd and King Abdullah intersection, with smoke coming out of one vehicle and nor | direct |
| 11:53:35 | drone:drone-tello-01 | llm_vision | Aerial frames show a multi-vehicle collision in the middle of the intersection with a silver SUV and white veh | direct |

Confidence 100%: log-odds evidence fusion with documented source reliabilities (KB-02 §12). Contributions (log-odds): citizen:citizen-app direct +2.00, drone:drone-tello-01 direct +3.58, camera:cam-int-a-01 consistent +0.78, sensor:env-int-a-01 consistent +0.97

Investigation tools used: nearby_events, sensor_history, traffic_flow, weather

## Recommended actions
| # | Action | Responder | Status | Policy |
|---|---|---|---|---|
| 1 | Dispatch Saudi Red Crescent Authority (997) from Red Crescent Station - Al Olaya (4.6 km) to Intersection A (King Fahd Rd / King Abdullah Rd), approaching from the north-west (upwind) via Al Takhassusi St for triage and potential transport to Olaya Medical Complex (3.0 km). | Saudi Red Crescent (997) | sent in an earlier run | KB-01 §4.1, KB-02 §5.1, KB-03 §5.1, KB-04 §3.1 |
| 2 | Dispatch Civil Defense (998) from Civil Defense Station 12 - Al Mursalat (1.4 km) to Intersection A (King Fahd Rd / King Abdullah Rd), approaching from the north-west (upwind) via Al Takhassusi St to address vehicle smoke and investigate sensor env-int-a-01 readings (5.3 %/m). | Civil Defense (998) | sent in an earlier run | KB-01 §4.3, KB-02 §5.1, KB-03 §4.1, KB-03 §4.2, KB-03 §5.1 |
| 3 | Dispatch Traffic Police (993) from Traffic Police - North Sector (2.1 km) to Intersection A (King Fahd Rd / King Abdullah Rd), approaching from the north-west (upwind) via Al Takhassusi St to secure the 3-lane blockage and manage scene traffic. | Traffic Police (993) | sent in an earlier run | KB-01 §4.1, KB-02 §5.1, KB-03 §5.1 |
| 4 | Notify Traffic Management Centre of INC-1043 at Intersection A (King Fahd Rd / King Abdullah Rd) to adjust traffic signals and mitigate heavy congestion across the 3 blocked lanes. | Traffic Management Centre | sent | KB-01 §4.1 |
| 5 | Recommend activating pre-approved diversions at INT-A pending duty-officer approval: Northbound King Fahd Rd exit early at Al Takhassusi St north to Northern Ring Rd; Eastbound King Abdullah Rd via Olaya St northbound to Imam Saud bin Abdulaziz Rd; Westbound King Abdullah Rd via Al Takhassusi St southbound; divert heavy vehicles (>3.5 tonnes) at the previous major interchange. | Traffic Management Centre | approved in an earlier run; not sent again | KB-01 §10.1, KB-01 §10.2, KB-01 §11.4 |
| 6 | Notify the Environment Authority (National Center for Environmental Compliance) of smoke obscuration above alert threshold (5.3 %/m, peaking at 6.3 %/m on sensor env-int-a-01) at Intersection A (King Fahd Rd / King Abdullah Rd). | Environment authority (NCEC) | sent | KB-03 §4.1 |
| 7 | Notify COC Duty Officer within 2 minutes of High-severity classification (100% confidence) for INC-1043 at Intersection A with all recommended response, diversion, and Level 2 escalation actions for review and approval. | COC duty officer | sent | KB-02 §2.2, KB-02 §4.1, KB-02 §5.2 |
| 8 | Recommend Level 2 (City) escalation broadcast to partner agencies upon COC Duty Officer approval, activating a multi-agency coordination cell with liaison officers from Traffic Police, Saudi Red Crescent, and Civil Defense for INC-1043 at Intersection A. | COC duty officer | approved in an earlier run; not sent again | KB-02 §3.3, KB-02 §5.1, KB-04 §4.2 |

## Duty officer decision
not_required by -

## Messages sent
**Traffic Management Centre** (automatic, notification)

> البلاغ INC-1043: حادث تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (100%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعطيات: 3 مركبات، إغلاق 3 مسارات وازدحام شديد، دخان 5.3 %/م (تنبيه 4). الاتجاه: من الشمال الغربي مع اتجاه الريح. الجهات المشاركة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء المطلوب: تعديل الإشارات المرورية في التقاطع أ لتخفيف الازدحام الشديد عبر المسارات الثلاثة المغلقة.
>
> INC-1043: Multi-vehicle collision. Severity: High, Confidence: High (100%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 3 vehicles involved, 3 lanes blocked causing heavy congestion, smoke 5.3 %/m (alert 4). Approach: from the north-west (upwind). Other agencies responding: Red Crescent, Civil Defense, Traffic Police. Action: Adjust traffic signals at Intersection A to mitigate heavy congestion across the 3 blocked lanes.

**Environment authority (NCEC)** (automatic, notification)

> البلاغ INC-1043: حادث تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (100%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعطيات: 3 مركبات، رصد دخان فوق عتبة التنبيه بنسبة 5.3 %/م وذروة 6.3 %/م على الحساس env-int-a-01 (تنبيه 4). الاتجاه: من الشمال الغربي مع اتجاه الريح. الجهات المشاركة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء المطلوب: متابعة وتقييم مستويات الدخان البيئية التي تجاوزت عتبة التنبيه في التقاطع أ.
>
> INC-1043: Multi-vehicle collision. Severity: High, Confidence: High (100%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 3 vehicles involved, smoke obscuration above alert threshold at 5.3 %/m peaking at 6.3 %/m on sensor env-int-a-01 (alert 4). Approach: from the north-west (upwind). Other agencies responding: Red Crescent, Civil Defense, Traffic Police. Action: Monitor and assess environmental smoke levels above alert threshold at Intersection A.

**COC duty officer** (automatic, notification)

> البلاغ INC-1043: حادث تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (100%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعطيات: 3 مركبات، إغلاق 3 مسارات، دخان 5.3 %/م (ذروة 6.3 %/م). الاتجاه: من الشمال الغربي مع اتجاه الريح. الجهات المشاركة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء المطلوب: إشعار عاجل خلال دقيقتين بتصنيف الخطورة العالية (ثقة 100%) ومراجعة إجراءات الاستجابة والتحويلات المقررة مسبقا والتصعيد للمستوى الثاني.
>
> INC-1043: Multi-vehicle collision. Severity: High, Confidence: High (100%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 3 vehicles, 3 lanes blocked, smoke 5.3 %/m (peak 6.3 %/m). Approach: from the north-west (upwind). Other agencies responding: Red Crescent, Civil Defense, Traffic Police. Action: Urgent notice within 2 minutes of High-severity (100% confidence) classification; review recommended response, pre-planned diversions, and Level 2 escalation actions.

## Drafts not sent
- Traffic Management Centre (notification): approved in an earlier run; not sent again
- COC duty officer (escalation broadcast): approved in an earlier run; not sent again

## Supporting sources
- **KB-01 §4.1** KB-01 Traffic Incident Response Procedures > 4. Mandatory responders by incident type: "**Multi-vehicle collision**: dispatch Saudi Red Crescent Authority (emergency medical services, 997), Traffic Police (993) and notify the Traffic Management Cen..."
- **KB-02 §5.1** KB-02 Emergency Escalation Guide > 5. Duty-officer approval: "Escalations at High severity or above require confirmation by the COC duty officer before the escalation notification is broadcast to partner agencies. Life-sav..."
- **KB-03 §5.1** KB-03 Environmental Hazard and Aerial Verification Protocol > 5. Approach and protection: "Responders approach smoke and fire scenes from upwind. Wind direction and speed are taken from the city weather feed. In Riyadh, the prevailing wind is from the..."
- **KB-04 §3.1** KB-04 Responder and Public Messaging Standard > 3. Responder alerts: "A responder alert contains, in this order:
- incident identifier and type;
- severity and confidence band;
- location: name, road and direction, and coordinates..."
- **KB-01 §4.3** KB-01 Traffic Incident Response Procedures > 4. Mandatory responders by incident type: "**Collision with fire or smoke**: in addition to 4.1 or 4.2, dispatch Civil Defense (fire and rescue, 998). Responders shall approach from upwind (see KB-03 sec..."
- **KB-03 §4.1** KB-03 Environmental Hazard and Aerial Verification Protocol > 4. Responders: "**Smoke or CO above alert threshold**: notify Civil Defense to investigate the source and the environment authority (National Center for Environmental Complianc..."
- **KB-03 §4.2** KB-03 Environmental Hazard and Aerial Verification Protocol > 4. Responders: "**Smoke near a road with traffic impact**: follow KB-01 section 4.3 (collision with fire or smoke)...."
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

## Review notes
- message to coc_duty_officer cut to 600 characters (KB-04 §3.2)

_Language model: 5 calls (0 failed), 59.1 s in total, models gemini-4-hydrogen; policy check passed on attempt 1._