# INC-1005: Multi-vehicle collision

**Location:** Intersection A - King Fahd Rd / King Abdullah Rd  
**Severity:** High  
**Confidence:** 91% (High)  
**Status:** active

Two-vehicle collision at Intersection A (King Fahd Rd / King Abdullah Rd) with confirmed smoke and severe traffic congestion; recommending immediate emergency dispatches approaching upwind from the north-west, COC duty officer notification, Level 2 escalation, pre-approved diversions, environmental authority notification, and aerial drone verification. Alerted at once: Saudi Red Crescent (997), Civil Defense (998), Traffic Police (993). Notified: COC duty officer, Traffic Management Centre, Environment authority (NCEC). Sent after the duty officer's decision: diversion, escalation broadcast, drone verification.

## Why this severity
- KB-03 §3.2: multi vehicle collision is High by default
- KB-03 §3.2: collision with fire or smoke
- Planner: Classified as High per KB-03 §3.2 and KB-08 §5.1 because the incident is a multi-vehicle collision (two vehicles involved) and involves confirmed smoke from one vehicle (sensor env-int-a-01 at 5.3 %/m, peaking at 6.3 %/m), with no casualties or trapped persons reported.

## Evidence
| Time (AST) | Source | Read by | Observation | Relation |
|---|---|---|---|---|
| 22:14:49 | camera:cam-int-a-01 | rule | Heavy congestion: 22 vehicles, mean speed 0.07 box-heights/s | consistent |
| 22:15:29 | sensor:env-int-a-01 | rule | Smoke obscuration 5.3 %/m, above the 4 %/m alert threshold | consistent |
| 22:16:19 | citizen:citizen-app | llm_text | Two cars crashed in the middle of the King Fahd and King Abdullah intersection, with smoke coming from one veh | direct |

Confidence 91%: log-odds evidence fusion with documented source reliabilities (KB-03 §5). Contributions (log-odds): citizen:citizen-app direct +2.00, sensor:env-int-a-01 consistent +0.97, camera:cam-int-a-01 consistent +0.78

Investigation tools used: nearby_events, sensor_history, traffic_flow, weather

## Recommended actions
| # | Action | Responder | Status | Policy |
|---|---|---|---|---|
| 1 | Dispatch Saudi Red Crescent Authority from Red Crescent Station - Al Olaya (4.6 km) immediately to Intersection A (King Fahd Rd / King Abdullah Rd), approaching upwind from the north-west via Al Takhassusi St, for occupant assessment, triage, and transport to Olaya Medical Complex (3.0 km) if injuries are found. | Saudi Red Crescent (997) | sent | KB-01 §4.1, KB-02 §5.1, KB-05 §5.1, KB-07 §3.1 |
| 2 | Dispatch Civil Defense from Civil Defense Station 12 - Al Mursalat (1.4 km) immediately to Intersection A (King Fahd Rd / King Abdullah Rd), approaching upwind from the north-west via Al Takhassusi St, to investigate and suppress the vehicle smoke and secure the hazard. | Civil Defense (998) | sent | KB-01 §4.3, KB-02 §5.1, KB-05 §4.1, KB-05 §4.2, KB-05 §5.1 |
| 3 | Dispatch Traffic Police from Traffic Police - North Sector (2.1 km) immediately to Intersection A (King Fahd Rd / King Abdullah Rd), approaching upwind from the north-west via Al Takhassusi St, to secure the scene, determine blocked lanes, and manage collision response. | Traffic Police (993) | sent | KB-01 §4.1, KB-02 §5.1, KB-05 §5.1 |
| 4 | Notify the COC duty officer within 2 minutes of classification with the 91% (High) classification confidence and recommended response actions, requesting approval for Level 2 escalation, pre-approved diversions, and aerial drone verification. | COC duty officer | sent | KB-02 §2.2, KB-02 §4.1, KB-02 §5.1 |
| 5 | Notify Traffic Management Centre to adjust signal timings and manage severe congestion at Intersection A (King Fahd Rd / King Abdullah Rd) across all approaches. | Traffic Management Centre | sent | KB-01 §4.1 |
| 6 | Recommend activating pre-approved diversions at INT-A upon duty-officer approval: Northbound King Fahd Rd exit early at Al Takhassusi St north to Northern Ring Rd; Eastbound King Abdullah Rd via Olaya St northbound to Imam Saud bin Abdulaziz Rd; Westbound King Abdullah Rd via Al Takhassusi St southbound; and divert heavy vehicles over 3.5 tonnes at the previous major interchange. | Traffic Management Centre | sent after approval | KB-04 §2.2, KB-04 §3.4 |
| 7 | Recommend initiating Level 2 - City escalation upon COC duty-officer approval to activate a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent, and Civil Defense and broadcast the escalation notice to partner agencies. | COC duty officer | sent after approval | KB-02 §3.3, KB-02 §5.1, KB-07 §4.2 |
| 8 | Notify the Environment Authority (National Center for Environmental Compliance) of smoke obscuration above alert threshold (5.3 %/m, peaking at 6.3 %/m on sensor env-int-a-01) at Intersection A (King Fahd Rd / King Abdullah Rd). | Environment authority (NCEC) | sent | KB-05 §4.1 |
| 9 | Recommend tasking the nearest available aerial drone unit to Intersection A (King Fahd Rd / King Abdullah Rd) for observe-only verification at 60 metres or higher to assess blocked lanes, vehicle positions, and smoke conditions. | Drone unit | sent after approval | KB-06 §3.1, KB-06 §3.2, KB-06 §5.2 |

## Duty officer decision
approve by COC duty officer (demo): Diversion and advisory approved; drone verification approved.

## Messages sent
**Saudi Red Crescent (997)** (immediate, dispatch)

> INC-1005 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578) | عدد المركبات: 2، بلاغ عن دخان، مستشعر الطريق: دخان 5.3 %/م (حد التنبيه 4) | الاقتراب من جهة الشمال الغربي (عكس اتجاه الريح) | جهات مستجيبة أخرى: الدفاع المدني (998)، المرور (993) | المطلوب: الفرز الطبي ونقل المصابين
>
> INC-1005 | Multi-vehicle collision | HIGH, confidence High | Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578) | 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4) | Approach from the north-west (upwind) | Also responding: Civil Defense (998), Traffic Police (993) | Requested: EMS triage and transport

**Civil Defense (998)** (immediate, dispatch)

> INC-1005 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578) | عدد المركبات: 2، بلاغ عن دخان، مستشعر الطريق: دخان 5.3 %/م (حد التنبيه 4) | الاقتراب من جهة الشمال الغربي (عكس اتجاه الريح) | جهات مستجيبة أخرى: هيئة الهلال الأحمر السعودي (997)، المرور (993) | المطلوب: الإطفاء والإنقاذ: تحديد مصدر الدخان والسيطرة عليه
>
> INC-1005 | Multi-vehicle collision | HIGH, confidence High | Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578) | 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4) | Approach from the north-west (upwind) | Also responding: Saudi Red Crescent (997), Traffic Police (993) | Requested: fire and rescue: find and control the smoke source

**Traffic Police (993)** (immediate, dispatch)

> INC-1005 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578) | عدد المركبات: 2، بلاغ عن دخان، مستشعر الطريق: دخان 5.3 %/م (حد التنبيه 4) | الاقتراب من جهة الشمال الغربي (عكس اتجاه الريح) | جهات مستجيبة أخرى: هيئة الهلال الأحمر السعودي (997)، الدفاع المدني (998) | المطلوب: تأمين الموقع وتنظيم حركة المرور
>
> INC-1005 | Multi-vehicle collision | HIGH, confidence High | Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578) | 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4) | Approach from the north-west (upwind) | Also responding: Saudi Red Crescent (997), Civil Defense (998) | Requested: secure the scene and control traffic

**COC duty officer** (automatic, notification)

> الحادث INC-1005، تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (91%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان متورطتان، دخان مرصود، مستشعر الدخان 5.3 %/م (تنبيه 4)، ازدحام شديد. الاقتراب: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء المطلوب: مراجعة تصنيف الثقة العالية (91%) واتخاذ القرار بشأن التصعيد للمستوى 2 والتحويلات المرورية المحددة والتحقق عبر الطائرة المسيرة.
>
> INC-1005, Multi-vehicle collision. Severity: High, Confidence: High (91%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4), severe congestion. Approach: from the north-west (upwind). Other agencies responding: Red Crescent, Civil Defense, Traffic Police. Action: Review 91% High confidence classification and decide on Level 2 escalation, designated traffic diversions, and aerial drone verification.

**Traffic Management Centre** (automatic, notification)

> الحادث INC-1005، تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (91%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان متورطتان، دخان مرصود، مستشعر الدخان 5.3 %/م (تنبيه 4)، ازدحام شديد. الاقتراب: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء المطلوب: تعديل توقيت الإشارات المرورية وإدارة الازدحام الشديد في التقاطع أ عبر جميع الاتجاهات.
>
> INC-1005, Multi-vehicle collision. Severity: High, Confidence: High (91%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4), severe congestion. Approach: from the north-west (upwind). Other agencies responding: Red Crescent, Civil Defense, Traffic Police. Action: Adjust signal timings and manage severe congestion at Intersection A across all approaches.

**Environment authority (NCEC)** (automatic, notification)

> الحادث INC-1005، تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (91%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان متورطتان، دخان مرصود، عتامة الدخان على المستشعر env-int-a-01 تبلغ 5.3 %/م وبلغت ذروتها 6.3 %/م (تنبيه 4). الاقتراب: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء المطلوب: تقييم ومراقبة عتامة الدخان التي تجاوزت حد التنبيه في التقاطع أ.
>
> INC-1005, Multi-vehicle collision. Severity: High, Confidence: High (91%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke reported, sensor env-int-a-01 smoke obscuration 5.3 %/m peaking at 6.3 %/m (alert 4). Approach: from the north-west (upwind). Other agencies responding: Red Crescent, Civil Defense, Traffic Police. Action: Assess and monitor smoke obscuration above alert threshold at Intersection A.

**Traffic Management Centre** (after_approval, notification)

> الحادث INC-1005، تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (91%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان، دخان 5.3 %/م (تنبيه 4)، ازدحام شديد. الاقتراب: الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء المطلوب: تفعيل تحويلات التقاطع أ: طريق الملك فهد شمالا مخرج التخصصي للطريق الدائري الشمالي؛ الملك عبدالله شرقا عبر العليا شمالا لطريق الإمام سعود بن عبدالعزيز؛ الملك عبدالله غربا عبر التخصصي جنوبا؛ وتحويل الشاحنات فوق 3.5 طن عند التقاطع الرئيسي السابق.
>
> INC-1005, Multi-vehicle collision. Severity: High, Confidence: High (91%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles, smoke 5.3 %/m (alert 4), severe congestion. Approach: north-west (upwind). Other agencies: Red Crescent, Civil Defense, Traffic Police. Action: Activate INT-A diversions: NB King Fahd Rd exit Al Takhassusi St to Northern Ring Rd; EB King Abdullah Rd via Olaya St NB to Imam Saud bin Abdulaziz Rd; WB King Abdullah Rd via Al Takhassusi St SB; divert >3.5t heavy vehicles at prior major interchange.

**COC duty officer** (after_approval, escalation broadcast)

> الحادث INC-1005، تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (91%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان، دخان 5.3 %/م (تنبيه 4)، ازدحام شديد. الاقتراب: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء المطلوب: بدء التصعيد للمستوى 2 - مستوى المدينة (KB-07 §4.1، الثقة عالية 91%)؛ تفعيل خلية التنسيق المشتركة مع ضباط ارتباط المرور والهلال الأحمر والدفاع المدني، تنفيذ التحويلات والتحقق بالمسيرة، وتعميم إشعار التصعيد للجهات الشريكة.
>
> INC-1005, Multi-vehicle collision. Severity: High, Confidence: High (91%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke 5.3 %/m (alert 4), severe congestion. Approach: from the north-west (upwind). Other agencies responding: Red Crescent, Civil Defense, Traffic Police. Action: Initiate Level 2 - City escalation (KB-07 §4.1, High 91%); activate multi-agency coordination cell with Traffic Police, Red Crescent, and Civil Defense liaisons, deploy diversions and drone verification, and broadcast notice to partner agencies.

**Drone unit** (after_approval, notification)

> الحادث INC-1005، تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (91%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان متورطتان، دخان مرصود، مستشعر الدخان 5.3 %/م (تنبيه 4)، ازدحام شديد. الاقتراب: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء المطلوب: توجيه أقرب وحدة طائرة مسيرة إلى التقاطع أ للتحقق بالرصد فقط على ارتفاع 60 مترا فأكثر لتقييم المسارات المغلقة ومواقع المركبات وحالة الدخان.
>
> INC-1005, Multi-vehicle collision. Severity: High, Confidence: High (91%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4), severe congestion. Approach: from the north-west (upwind). Other agencies responding: Red Crescent, Civil Defense, Traffic Police. Action: Deploy nearest aerial drone unit to Intersection A for observe-only verification at 60m or higher to assess blocked lanes, vehicle positions, and smoke conditions.

## Public advisory
حادث مروري عند التقاطع أ (طريق الملك فهد / طريق الملك عبدالله) يسبب ازدحاما مروريا شديدا في جميع الاتجاهات. يرجى استخدام الطرق البديلة: المتجهون شمالا على طريق الملك فهد المخرج المبكر عند شارع التخصصي شمالا إلى الطريق الدائري الشمالي؛ المتجهون شرقا على طريق الملك عبدالله عبر شارع العليا شمالا إلى طريق الإمام سعود بن عبدالعزيز؛ المتجهون غربا على طريق الملك عبدالله عبر شارع التخصصي جنوبا.

Traffic incident at Intersection A (King Fahd Rd / King Abdullah Rd) causing severe traffic congestion in all directions. Motorists are advised to use alternative routes: Northbound King Fahd Rd exit early at Al Takhassusi St north to Northern Ring Rd; Eastbound King Abdullah Rd divert via Olaya St northbound to Imam Saud bin Abdulaziz Rd; Westbound King Abdullah Rd divert via Al Takhassusi St southbound.

## VMS
```
حادث مروري
التقاطع أ
اسلك طرقا بديلة

TRAFFIC COLLISION
INTERSECTION A
USE ALT ROUTES
```

## Supporting sources
- **KB-01 §4.1** KB-01 Traffic Incident Response Procedures > 4. Mandatory responders by incident type: "**Multi-vehicle collision**: dispatch Saudi Red Crescent Authority (emergency medical services, 997), Traffic Police (993) and notify the Traffic Management Cen..."
- **KB-02 §5.1** KB-02 Emergency Escalation Guide > 5. Duty-officer approval: "Escalations at High severity or above require confirmation by the COC duty officer before the escalation notification is broadcast to partner agencies. Life-sav..."
- **KB-05 §5.1** KB-05 Environmental Hazard Response Protocol > 5. Approach and protection: "Responders approach smoke and fire scenes from upwind. Wind direction and speed are taken from the city weather feed. In Riyadh, the prevailing wind is from the..."
- **KB-07 §3.1** KB-07 Responder and Public Messaging Standard > 3. Responder alerts: "A responder alert contains, in this order:
- incident identifier and type;
- severity and confidence band;
- location: name, road and direction, and coordinates..."
- **KB-01 §4.3** KB-01 Traffic Incident Response Procedures > 4. Mandatory responders by incident type: "**Collision with fire or smoke**: in addition to 4.1 or 4.2, dispatch Civil Defense (fire and rescue, 998). Responders shall approach from upwind (see KB-05 sec..."
- **KB-05 §4.1** KB-05 Environmental Hazard Response Protocol > 4. Responders: "**Smoke or CO above alert threshold**: notify Civil Defense to investigate the source and the environment authority (National Center for Environmental Complianc..."
- **KB-05 §4.2** KB-05 Environmental Hazard Response Protocol > 4. Responders: "**Smoke near a road with traffic impact**: follow KB-01 section 4.3 (collision with fire or smoke)...."
- **KB-02 §2.2** KB-02 Emergency Escalation Guide > 2. Notification rules: "**High severity and above**: the COC duty officer must always be notified, regardless of the incident type. The notification shall include the recommended actio..."
- **KB-02 §4.1** KB-02 Emergency Escalation Guide > 4. Timelines: "Notification of the COC duty officer for High severity: within 2 minutes of classification...."
- **KB-04 §2.2** KB-04 Traffic Diversion and Road Closure Rules > 2. When diversion is required: "A diversion plan shall be activated for any collision, vehicle fire or road obstruction classified High or Critical under KB-03...."
- **KB-04 §3.4** KB-04 Traffic Diversion and Road Closure Rules > 3. Choosing the diversion route: "Heavy vehicles (more than 3.5 tonnes) shall be diverted at the previous major interchange, not at the last exit before the scene...."
- **KB-02 §3.3** KB-02 Emergency Escalation Guide > 3. Escalation levels: "**Level 2 - City**: the COC activates a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent and Civil Defense. Applies to Hig..."
- **KB-07 §4.2** KB-07 Responder and Public Messaging Standard > 4. Escalation notices: "An escalation notice at High severity or above is broadcast to partner agencies only after duty-officer approval (KB-02 section 5.1). The notice records the app..."
- **KB-06 §3.1** KB-06 Aerial Drone Verification Operations > 3. Tasking and authorisation: "Every newly opened incident of Medium severity or above is recommended for aerial verification. The recommendation appears on the operator console with the inci..."
- **KB-06 §3.2** KB-06 Aerial Drone Verification Operations > 3. Tasking and authorisation: "Patrol units fly under a standing authorisation for verification flights at 60 metres or higher, observe-only. The operator confirms each tasking with one actio..."
- **KB-06 §5.2** KB-06 Aerial Drone Verification Operations > 5. On-scene observation: "The verification pipeline runs the same object detection as the fixed cameras, using a model trained for aerial viewpoints, and counts persons, vehicles and sto..."
- **KB-03 §3.2** KB-03 Incident Severity Classification Matrix > 3. Severity criteria > 3.2 High: "An incident is High, unless it is Critical, when any of the following holds:
- The incident type is a multi-vehicle collision, a vehicle fire, or a pedestrian s..."

_Language model: 5 calls (0 failed), 236.1 s in total, models gemini-4-hydrogen; policy check passed on attempt 1._