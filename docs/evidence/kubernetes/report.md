# INC-1001: Multi-vehicle collision

**Location:** Intersection A - King Fahd Rd / King Abdullah Rd  
**Severity:** High  
**Confidence:** 92% (High)  
**Status:** active

High-severity multi-vehicle collision (92% confidence) involving two vehicles with smoke at Intersection A (King Fahd Rd / King Abdullah Rd), blocking northbound traffic with rapid congestion of 22-24 vehicles. Immediate life-saving dispatch of Red Crescent, Civil Defense, and Traffic Police from the north-west (upwind), notification of Traffic Management, Environment Authority, and COC duty officer, plus recommended Level 2 escalation, pre-approved diversions at INT-A, and aerial verification. Alerted at once: Saudi Red Crescent (997), Civil Defense (998), Traffic Police (993). Notified: Traffic Management Centre, Environment authority (NCEC), COC duty officer. Sent after the duty officer's decision: diversion, escalation broadcast. Approved, but the drone could not fly: drone verification.

## Why this severity
- KB-02 §10.2: multi vehicle collision is High by default
- KB-02 §10.2: collision with fire or smoke
- Planner: Minimum severity is High under KB-05 §5.1 and KB-02 §10.2 because the incident is a multi-vehicle collision involving two vehicles and is accompanied by confirmed smoke (sensor env-int-a-01 at 5.3 %/m, peaking at 6.3 %/m). No casualties or trapped persons are reported, so Critical criteria do not apply.

## Evidence
| Time (AST) | Source | Read by | Observation | Relation |
|---|---|---|---|---|
| 13:37:17 | camera:cam-int-a-01 | rule | Heavy congestion: 22 vehicles, mean speed 0.07 box-heights/s | consistent |
| 13:37:57 | sensor:env-int-a-01 | rule | Smoke obscuration 5.3 %/m, above the 4 %/m alert threshold | consistent |
| 13:38:47 | citizen:citizen-app | llm_text | Two cars crashed at the King Fahd and King Abdullah intersection, with smoke coming from one vehicle and north | direct |

Confidence 92%: log-odds evidence fusion with documented source reliabilities (KB-02 §12). Contributions (log-odds): citizen:citizen-app direct +2.00, camera:cam-int-a-01 consistent +0.78, sensor:env-int-a-01 consistent +0.97

Investigation tools used: nearby_events, sensor_history, traffic_flow, weather

## Recommended actions
| # | Action | Responder | Status | Policy |
|---|---|---|---|---|
| 1 | Dispatch Red Crescent from Red Crescent Station - Al Olaya (4.6 km) to Intersection A (King Fahd Rd / King Abdullah Rd, northbound), approaching from the north-west (upwind) via Al Takhassusi St, for triage and potential transport to Olaya Medical Complex (3.0 km). | Saudi Red Crescent (997) | sent | KB-01 §4.1, KB-02 §5.1, KB-03 §5.1, KB-04 §3.1 |
| 2 | Dispatch Civil Defense from Civil Defense Station 12 - Al Mursalat (1.4 km) to Intersection A (King Fahd Rd / King Abdullah Rd, northbound), approaching from the north-west (upwind) via Al Takhassusi St, to investigate and suppress vehicle smoke and potential fire. | Civil Defense (998) | sent | KB-01 §4.3, KB-02 §5.1, KB-03 §4.2, KB-03 §5.1, KB-04 §3.1 |
| 3 | Dispatch Traffic Police from Traffic Police - North Sector (2.1 km) to Intersection A (King Fahd Rd / King Abdullah Rd, northbound), approaching from the north-west (upwind) via Al Takhassusi St, to secure the scene and manage traffic. | Traffic Police (993) | sent | KB-01 §4.1, KB-02 §5.1, KB-03 §5.1, KB-04 §3.1 |
| 4 | Notify Traffic Management Centre of the High-severity multi-vehicle collision at Intersection A (King Fahd Rd / King Abdullah Rd, northbound) to manage signals and traffic flow for the 22-24 backed-up vehicles. | Traffic Management Centre | sent | KB-01 §4.1 |
| 5 | Recommend activating pre-approved diversions at Intersection A (INT-A) pending duty-officer approval: divert northbound King Fahd Rd at Al Takhassusi St north to Northern Ring Rd, eastbound King Abdullah Rd via Olaya St northbound to Imam Saud bin Abdulaziz Rd, and westbound King Abdullah Rd via Al Takhassusi St southbound, diverting heavy vehicles over 3.5 tonnes at the previous major interchange. | Traffic Management Centre | sent after approval | KB-01 §10.2, KB-01 §11.4 |
| 6 | Notify the Environment Authority (National Center for Environmental Compliance) of smoke obscuration above alert threshold (5.3 %/m, peaking at 6.3 %/m on sensor env-int-a-01) at Intersection A (King Fahd Rd / King Abdullah Rd). | Environment authority (NCEC) | sent | KB-03 §4.1 |
| 7 | Notify the COC duty officer within 2 minutes of classification with recommended actions and 92% (High) confidence for INC-1001 at Intersection A (King Fahd Rd / King Abdullah Rd) to review and approve escalation, diversions, and aerial verification. | COC duty officer | sent | KB-02 §2.2, KB-02 §4.1, KB-02 §5.1, KB-02 §5.2 |
| 8 | Recommend Level 2 City escalation broadcast to partner agencies to activate a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent, and Civil Defense upon COC duty officer approval. | COC duty officer | sent after approval | KB-02 §3.3, KB-02 §5.1, KB-04 §4.2 |
| 9 | Recommend tasking the nearest available drone unit to Intersection A (King Fahd Rd / King Abdullah Rd) for observe-only aerial verification at 60 metres or higher with no descent over responders, subject to operator confirmation. | Drone unit | not_flown | KB-03 §10.1, KB-01 §3.4, KB-03 §14.1 |

## Duty officer decision
approve by COC duty officer (demo): Diversion, escalation and the drone flight approved.
Drone not flown: drone-tello-01 is offline: start the drone bridge on the edge box.

## Messages sent
**Saudi Red Crescent (997)** (immediate, dispatch)

> INC-1001 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578) | عدد المركبات: 2، بلاغ عن دخان، مستشعر الطريق: دخان 5.3 %/م (حد التنبيه 4) | الاقتراب من جهة الشمال الغربي (عكس اتجاه الريح) | جهات مستجيبة أخرى: الدفاع المدني (998)، المرور (993) | المطلوب: الفرز الطبي ونقل المصابين
>
> INC-1001 | Multi-vehicle collision | HIGH, confidence High | Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578) | 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4) | Approach from the north-west (upwind) | Also responding: Civil Defense (998), Traffic Police (993) | Requested: EMS triage and transport

**Civil Defense (998)** (immediate, dispatch)

> INC-1001 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578) | عدد المركبات: 2، بلاغ عن دخان، مستشعر الطريق: دخان 5.3 %/م (حد التنبيه 4) | الاقتراب من جهة الشمال الغربي (عكس اتجاه الريح) | جهات مستجيبة أخرى: هيئة الهلال الأحمر السعودي (997)، المرور (993) | المطلوب: الإطفاء والإنقاذ: تحديد مصدر الدخان والسيطرة عليه
>
> INC-1001 | Multi-vehicle collision | HIGH, confidence High | Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578) | 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4) | Approach from the north-west (upwind) | Also responding: Saudi Red Crescent (997), Traffic Police (993) | Requested: fire and rescue: find and control the smoke source

**Traffic Police (993)** (immediate, dispatch)

> INC-1001 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578) | عدد المركبات: 2، بلاغ عن دخان، مستشعر الطريق: دخان 5.3 %/م (حد التنبيه 4) | الاقتراب من جهة الشمال الغربي (عكس اتجاه الريح) | جهات مستجيبة أخرى: هيئة الهلال الأحمر السعودي (997)، الدفاع المدني (998) | المطلوب: تأمين الموقع وتنظيم حركة المرور
>
> INC-1001 | Multi-vehicle collision | HIGH, confidence High | Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578) | 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4) | Approach from the north-west (upwind) | Also responding: Saudi Red Crescent (997), Civil Defense (998) | Requested: secure the scene and control traffic

**Traffic Management Centre** (automatic, notification)

> INC-1001: تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: تورط مركبتين، دخان 5.3 %/م (تنبيه 4)، إغلاق المسار المتجه شمالاً وتكدس 22-24 مركبة. الاقتراب: من الشمال الغربي (عكس الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء: إدارة الإشارات وتنظيم الحركة المرورية للمركبات المتكدسة وعددها 22-24 مركبة.
>
> INC-1001: Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke 5.3 %/m (alert 4), northbound blocked with 22-24 vehicles backed up. Approach: north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Manage traffic signals and flow for the 22-24 backed-up vehicles northbound.

**Environment authority (NCEC)** (automatic, notification)

> INC-1001: تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: تورط مركبتين، بلاغ عن دخان، قراءة مستشعر الطريق 5.3 %/م (تنبيه 4) وبلغت ذروتها 6.3 %/م على المستشعر env-int-a-01. الاقتراب: من الشمال الغربي (عكس الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء: رصد مستويات حجب الرؤية بالدخان التي تتجاوز حد التنبيه في الموقع.
>
> INC-1001: Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4), peaking at 6.3 %/m on sensor env-int-a-01. Approach: north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Monitor smoke obscuration levels exceeding the alert threshold at the site.

**COC duty officer** (automatic, notification)

> INC-1001: تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان، دخان 5.3 %/م (تنبيه 4)، إغلاق المتجه شمالاً وتكدس 22-24 مركبة. الاقتراب: من الشمال الغربي (عكس الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء: مراجعة الحادث INC-1001 (بثقة عالية 92%) خلال دقيقتين بشأن التصعيد للمستوى الثاني والتحويلات المحددة للتقاطع أ والتحقق الجوي.
>
> INC-1001: Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke 5.3 %/m (alert 4), northbound blocked with 22-24 vehicles. Approach: north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Review INC-1001 (92% High confidence) within 2 minutes regarding Level 2 escalation, designated INT-A diversions, and aerial verification.

**Traffic Management Centre** (after_approval, notification)

> INC-1001: تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان، دخان 5.3 %/م (تنبيه 4)، إغلاق المتجه شمالاً (22-24 مركبة). الاقتراب: من الشمال الغربي (عكس الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء: تفعيل تحويلات التقاطع أ: طريق الملك فهد شمالاً عبر التخصصي للدائري الشمالي؛ الملك عبدالله شرقاً عبر العليا شمالاً لطريق الإمام سعود بن عبدالعزيز؛ غرباً عبر التخصصي جنوباً؛ تحويل المركبات فوق 3.5 طن عند التقاطع الرئيسي السابق.
>
> INC-1001: Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles, smoke 5.3 %/m (alert 4), NB blocked (22-24 vehicles). Approach: north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Activate INT-A diversions: NB King Fahd at Al Takhassusi St to Northern Ring Rd; EB King Abdullah via Olaya St north to Imam Saud bin Abdulaziz Rd; WB via Al Takhassusi St south; divert vehicles over 3.5t at prior major interchange.

**COC duty officer** (after_approval, escalation broadcast)

> INC-1001: تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان، دخان 5.3 %/م (تنبيه 4)، إغلاق المتجه شمالاً (22-24 مركبة). الاقتراب: من الشمال الغربي (عكس الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء: إصدار تعميم التصعيد للمدينة المستوى 2 (بثقة 92%) وفق سياسة الاستجابة لتفعيل خلية تنسيق متعددة الجهات بضباط ارتباط من المرور والهلال الأحمر والدفاع المدني مع تحويلات التقاطع أ والتحقق الجوي.
>
> INC-1001: Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles, smoke 5.3 %/m (alert 4), NB blocked (22-24 vehicles). Approach: north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Issue Level 2 City escalation broadcast (92% confidence) per city response policy to activate a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent, and Civil Defense, alongside INT-A diversions and aerial verification.

**Drone unit** (after_approval, notification)

> INC-1001: تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413، 46.6578). المعروف: مركبتان، دخان 5.3 %/م (تنبيه 4)، إغلاق المتجه شمالاً (22-24 مركبة). الاقتراب: من الشمال الغربي (عكس الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. الإجراء: إرسال أقرب وحدة طائرات مسيرة متاحة للتحقق الجوي بالمراقبة فقط على ارتفاع 60 متراً أو أعلى دون الهبوط فوق المستجيبين، رهناً بتأكيد المشغل.
>
> INC-1001: Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke 5.3 %/m (alert 4), northbound blocked with 22-24 vehicles. Approach: north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Deploy nearest available drone unit for observe-only aerial verification at 60 metres or higher with no descent over responders, subject to operator confirmation.

## Drafts not sent
- Drone unit (notification): not approved

## Public advisory
تسبب حادث مروري عند التقاطع أ (طريق الملك فهد / طريق الملك عبدالله) في إغلاق المسارات المتجهة شمالاً وازدحام مروري كثيف. يرجى استخدام الطرق البديلة: للمتجهين شمالاً على طريق الملك فهد الخروج مبكراً عبر شارع التخصصي نحو الطريق الدائري الشمالي؛ للمتجهين شرقاً على طريق الملك عبدالله التحويل عبر شارع العليا شمالاً إلى طريق الإمام سعود بن عبدالعزيز؛ وللمتجهين غرباً التحويل عبر شارع التخصصي جنوباً.

Traffic incident at Intersection A (King Fahd Rd / King Abdullah Rd) is blocking northbound lanes and causing heavy congestion. Please use alternative routes: northbound King Fahd Rd traffic exit early at Al Takhassusi St toward Northern Ring Rd; eastbound King Abdullah Rd divert via Olaya St north to Imam Saud bin Abdulaziz Rd; westbound divert via Al Takhassusi St south.

## VMS
```
حادث مروري
طريق الملك فهد أ
اسلك طرق بديلة

TRAFFIC INCIDENT
INT-A KING FAHD RD
TAKE ALT ROUTES
```

## Supporting sources
- **KB-01 §4.1** KB-01 Traffic Incident Response Procedures > 4. Mandatory responders by incident type: "**Multi-vehicle collision**: dispatch Saudi Red Crescent Authority (emergency medical services, 997), Traffic Police (993) and notify the Traffic Management Cen..."
- **KB-02 §5.1** KB-02 Emergency Escalation Guide > 5. Duty-officer approval: "Escalations at High severity or above require confirmation by the COC duty officer before the escalation notification is broadcast to partner agencies. Life-sav..."
- **KB-03 §5.1** KB-03 Environmental Hazard and Aerial Verification Protocol > 5. Approach and protection: "Responders approach smoke and fire scenes from upwind. Wind direction and speed are taken from the city weather feed. In Riyadh, the prevailing wind is from the..."
- **KB-04 §3.1** KB-04 Responder and Public Messaging Standard > 3. Responder alerts: "A responder alert contains, in this order:
- incident identifier and type;
- severity and confidence band;
- location: name, road and direction, and coordinates..."
- **KB-01 §4.3** KB-01 Traffic Incident Response Procedures > 4. Mandatory responders by incident type: "**Collision with fire or smoke**: in addition to 4.1 or 4.2, dispatch Civil Defense (fire and rescue, 998). Responders shall approach from upwind (see KB-03 sec..."
- **KB-03 §4.2** KB-03 Environmental Hazard and Aerial Verification Protocol > 4. Responders: "**Smoke near a road with traffic impact**: follow KB-01 section 4.3 (collision with fire or smoke)...."
- **KB-01 §10.2** KB-01 Traffic Incident Response Procedures > 10. When diversion is required: "A diversion plan shall be activated for any collision, vehicle fire or road obstruction classified High or Critical under KB-02...."
- **KB-01 §11.4** KB-01 Traffic Incident Response Procedures > 11. Choosing the diversion route: "Heavy vehicles (more than 3.5 tonnes) shall be diverted at the previous major interchange, not at the last exit before the scene...."
- **KB-03 §4.1** KB-03 Environmental Hazard and Aerial Verification Protocol > 4. Responders: "**Smoke or CO above alert threshold**: notify Civil Defense to investigate the source and the environment authority (National Center for Environmental Complianc..."
- **KB-02 §2.2** KB-02 Emergency Escalation Guide > 2. Notification rules: "**High severity and above**: the COC duty officer must always be notified, regardless of the incident type. The notification shall include the recommended actio..."
- **KB-02 §4.1** KB-02 Emergency Escalation Guide > 4. Timelines: "Notification of the COC duty officer for High severity: within 2 minutes of classification...."
- **KB-02 §5.2** KB-02 Emergency Escalation Guide > 5. Duty-officer approval: "The duty officer may approve, modify (for example change severity) or reject the recommended escalation. The decision, the officer's identity and a short justif..."
- **KB-02 §3.3** KB-02 Emergency Escalation Guide > 3. Escalation levels: "**Level 2 - City**: the COC activates a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent and Civil Defense. Applies to Hig..."
- **KB-04 §4.2** KB-04 Responder and Public Messaging Standard > 4. Escalation notices: "An escalation notice at High severity or above is broadcast to partner agencies only after duty-officer approval (KB-02 section 5.1). The notice records the app..."
- **KB-03 §10.1** KB-03 Environmental Hazard and Aerial Verification Protocol > 10. Tasking and authorisation: "Every newly opened incident of Medium severity or above is recommended for aerial verification. The recommendation appears on the operator console with the inci..."
- **KB-01 §3.4** KB-01 Traffic Incident Response Procedures > 3. Detection and verification: "The city drone unit flies a continuous patrol of traffic hotspots and streams video at all times. Every newly opened incident of Medium severity or above is rec..."
- **KB-03 §14.1** KB-03 Environmental Hazard and Aerial Verification Protocol > 14. Drone privacy and data handling: "Drone video is used only for incident verification. It is not used for identification of individuals or for enforcement...."
- **KB-02 §10.2** KB-02 Emergency Escalation Guide > 10. Severity criteria > 10.2 High: "An incident is High, unless it is Critical, when any of the following holds:
- The incident type is a multi-vehicle collision, a vehicle fire, or a pedestrian s..."

_Language model: 5 calls (0 failed), 53.2 s in total, models gemini-4-hydrogen; policy check passed on attempt 1._