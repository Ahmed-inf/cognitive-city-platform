# INC-1002: Multi-vehicle collision

**Location:** Intersection A - King Fahd Rd / King Abdullah Rd  
**Severity:** High  
**Confidence:** 92% (High)  
**Status:** active

Two-vehicle collision at Intersection A (King Fahd Rd / King Abdullah Rd, INT-A) with smoke from one vehicle confirmed by sensor env-int-a-01 (5.3 %/m, CO below alert) and heavy congestion (22 vehicles, 0.07 box-heights/s) on cam-int-a-01. Recommend immediate upwind dispatch of Red Crescent, Civil Defense, and Traffic Police, notification of Traffic Management, Environment Authority, and the COC duty officer, plus duty-officer-approved Level 2 escalation, INT-A traffic diversions, and drone verification. Alerted at once: Saudi Red Crescent (997), Civil Defense (998), Traffic Police (993). Notified: Traffic Management Centre, Environment authority (NCEC), COC duty officer. Sent after the duty officer's decision: diversion, escalation broadcast. Approved, but the drone could not fly: drone verification.

## Why this severity
- KB-02 §10.2: multi vehicle collision is High by default
- KB-02 §10.2: collision with fire or smoke
- Planner: Minimum severity is High under KB-05 §5.1 and KB-02 §10.2 because a multi-vehicle collision is High by default and involves confirmed smoke (env-int-a-01 at 5.3 %/m, peak 6.3 %/m); no casualties or trapped persons are reported to warrant Critical.

## Evidence
| Time (AST) | Source | Read by | Observation | Relation |
|---|---|---|---|---|
| 13:59:53 | camera:cam-int-a-01 | rule | Heavy congestion: 22 vehicles, mean speed 0.07 box-heights/s | consistent |
| 14:00:33 | sensor:env-int-a-01 | rule | Smoke obscuration 5.3 %/m, above the 4 %/m alert threshold | consistent |
| 14:01:23 | citizen:citizen-app | llm_text | Two cars crashed at the King Fahd and King Abdullah intersection, with smoke coming from one vehicle and north | direct |

Confidence 92%: log-odds evidence fusion with documented source reliabilities (KB-02 §12). Contributions (log-odds): citizen:citizen-app direct +2.00, sensor:env-int-a-01 consistent +0.97, camera:cam-int-a-01 consistent +0.78

Investigation tools used: nearby_events, sensor_history, traffic_flow, weather

## Recommended actions
| # | Action | Responder | Status | Policy |
|---|---|---|---|---|
| 1 | Dispatch Red Crescent EMS from Red Crescent Station - Al Olaya (4.6 km) to Intersection A (King Fahd Rd / King Abdullah Rd) approaching from the north-west (upwind, wind 315 deg at 18 km/h) via Al Takhassusi St for triage and transport standby to Olaya Medical Complex (3.0 km). | Saudi Red Crescent (997) | sent | KB-01 §4.1, KB-02 §5.1, KB-03 §5.1, KB-04 §3.1 |
| 2 | Dispatch Civil Defense from Civil Defense Station 12 - Al Mursalat (1.4 km) to Intersection A (King Fahd Rd / King Abdullah Rd) approaching from the north-west (upwind) to investigate and suppress vehicle smoke (5.3 %/m obscuration). | Civil Defense (998) | sent | KB-01 §4.3, KB-02 §5.1, KB-03 §4.1, KB-03 §4.2, KB-03 §5.1 |
| 3 | Dispatch Traffic Police from Traffic Police - North Sector (2.1 km) to Intersection A (King Fahd Rd / King Abdullah Rd) approaching from the north-west (upwind) for scene security and traffic control. | Traffic Police (993) | sent | KB-01 §4.1, KB-02 §5.1, KB-03 §5.1 |
| 4 | Notify Traffic Management Centre of the High-severity multi-vehicle collision with smoke at Intersection A (King Fahd Rd / King Abdullah Rd) to adjust signal timings and manage congestion (22 vehicles queued). | Traffic Management Centre | sent | KB-01 §4.1 |
| 5 | Recommend activating pre-approved diversions at INT-A pending duty-officer approval: Northbound King Fahd Rd exit early at Al Takhassusi St to Northern Ring Rd, Eastbound King Abdullah Rd via Olaya St northbound to Imam Saud bin Abdulaziz Rd, and Westbound King Abdullah Rd via Al Takhassusi St southbound; divert heavy vehicles over 3.5 tonnes at the previous major interchange. | Traffic Management Centre | sent after approval | KB-01 §10.2, KB-01 §11.4 |
| 6 | Notify the Environment Authority (National Center for Environmental Compliance) of smoke obscuration above alert threshold (5.3 %/m, peak 6.3 %/m on sensor env-int-a-01, CO below threshold) at Intersection A (King Fahd Rd / King Abdullah Rd) with north-west wind at 18 km/h. | Environment authority (NCEC) | sent | KB-03 §4.1 |
| 7 | Notify the COC duty officer within 2 minutes of High-severity classification for INC-1002 (multi_vehicle_collision, 92% High confidence) at Intersection A (King Fahd Rd / King Abdullah Rd) with recommended actions and request approval for Level 2 escalation, diversions, and aerial verification. | COC duty officer | sent | KB-02 §2.2, KB-02 §4.1, KB-02 §5.1, KB-02 §5.2 |
| 8 | Recommend broadcasting a Level 2 - City escalation notice upon COC duty-officer approval to activate a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent, and Civil Defense for INC-1002 at Intersection A (King Fahd Rd / King Abdullah Rd). | COC duty officer | sent after approval | KB-02 §3.3, KB-02 §5.1, KB-04 §4.2 |
| 9 | Recommend tasking the nearest available drone from the Drone Unit to Intersection A (King Fahd Rd / King Abdullah Rd) for observe-only aerial verification at 60 metres or higher with no descent over responders and no individual identification, pending confirmation. | Drone unit | not_flown | KB-01 §3.4, KB-03 §10.1, KB-03 §14.1 |

## Duty officer decision
approve by COC duty officer (demo): Diversion, escalation and the drone flight approved.
Drone not flown: drone-tello-01 is offline: start the drone bridge on the edge box.

## Messages sent
**Saudi Red Crescent (997)** (immediate, dispatch)

> INC-1002 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578) | عدد المركبات: 2، بلاغ عن دخان، مستشعر الطريق: دخان 5.3 %/م (حد التنبيه 4) | الاقتراب من جهة الشمال الغربي (عكس اتجاه الريح) | جهات مستجيبة أخرى: الدفاع المدني (998)، المرور (993) | المطلوب: الفرز الطبي ونقل المصابين
>
> INC-1002 | Multi-vehicle collision | HIGH, confidence High | Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578) | 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4) | Approach from the north-west (upwind) | Also responding: Civil Defense (998), Traffic Police (993) | Requested: EMS triage and transport

**Civil Defense (998)** (immediate, dispatch)

> INC-1002 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578) | عدد المركبات: 2، بلاغ عن دخان، مستشعر الطريق: دخان 5.3 %/م (حد التنبيه 4) | الاقتراب من جهة الشمال الغربي (عكس اتجاه الريح) | جهات مستجيبة أخرى: هيئة الهلال الأحمر السعودي (997)، المرور (993) | المطلوب: الإطفاء والإنقاذ: تحديد مصدر الدخان والسيطرة عليه
>
> INC-1002 | Multi-vehicle collision | HIGH, confidence High | Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578) | 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4) | Approach from the north-west (upwind) | Also responding: Saudi Red Crescent (997), Traffic Police (993) | Requested: fire and rescue: find and control the smoke source

**Traffic Police (993)** (immediate, dispatch)

> INC-1002 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578) | عدد المركبات: 2، بلاغ عن دخان، مستشعر الطريق: دخان 5.3 %/م (حد التنبيه 4) | الاقتراب من جهة الشمال الغربي (عكس اتجاه الريح) | جهات مستجيبة أخرى: هيئة الهلال الأحمر السعودي (997)، الدفاع المدني (998) | المطلوب: تأمين الموقع وتنظيم حركة المرور
>
> INC-1002 | Multi-vehicle collision | HIGH, confidence High | Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578) | 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4) | Approach from the north-west (upwind) | Also responding: Saudi Red Crescent (997), Civil Defense (998) | Requested: secure the scene and control traffic

**Traffic Management Centre** (automatic, notification)

> حادث INC-1002 تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعطيات: تصادم مركبتين، بلاغ عن دخان، قراءة مستشعر الدخان 5.3 %/م (تنبيه 4)، وازدحام شديد بتراكم 22 مركبة. المسار: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. المطلوب: تعديل توقيت الإشارات المرورية وإدارة الازدحام في التقاطع أ.
>
> INC-1002 Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke reported, roadside sensor smoke 5.3 %/m (alert 4), heavy congestion with 22 vehicles queued. Approach: from the north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Adjust signal timings and manage congestion at Intersection A.

**Environment authority (NCEC)** (automatic, notification)

> حادث INC-1002 تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعطيات: تصادم مركبتين، كثافة دخان فوق حد التنبيه بمعدل 5.3 %/م (ذروة 6.3 %/م على المستشعر env-int-a-01، تنبيه 4، أول أكسيد الكربون دون الحد)، رياح شمالية غربية بسرعة 18 كم/س. المسار: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. المطلوب: رصد جودة الهواء والأثر البيئي لانتشار الدخان.
>
> INC-1002 Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke obscuration above alert threshold at 5.3 %/m (peak 6.3 %/m on sensor env-int-a-01, alert 4, CO below threshold), north-west wind at 18 km/h. Approach: from the north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Monitor air quality and environmental impact from smoke dispersion.

**COC duty officer** (automatic, notification)

> حادث INC-1002 تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعطيات: مركبتان متصادمتان، بلاغ دخان، قراءة المستشعر 5.3 %/م (تنبيه 4)، وازدحام شديد (22 مركبة). المسار: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. المطلوب: إشعار فوري بالخطورة العالية ومراجعة التوصية بالتصعيد للمستوى 2 والتحويلات المرورية والتحقق الجوي.
>
> INC-1002 Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke reported, sensor smoke 5.3 %/m (alert 4), heavy congestion (22 vehicles). Approach: from the north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Immediate High-severity notification; review recommended Level 2 escalation, INT-A diversions, and aerial verification.

**Traffic Management Centre** (after_approval, notification)

> حادث INC-1002 تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعطيات: مركبتان، دخان 5.3 %/م (تنبيه 4)، ازدحام شديد. المسار: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. المطلوب: تفعيل تحويلات التقاطع أ: شمالا بشارع التخصصي للدائري الشمالي، شرقا عبر العليا شمالا لطريق الإمام سعود، غربا عبر التخصصي جنوبا، وتحويل الشاحنات فوق 3.5 طن عند التقاطع السابق.
>
> INC-1002 Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke 5.3 %/m (alert 4), heavy congestion. Approach: from the north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Activate INT-A diversions: NB King Fahd exit Al Takhassusi St to Northern Ring Rd; EB King Abdullah via Olaya St NB to Imam Saud Rd; WB King Abdullah via Al Takhassusi St SB; divert >3.5t at prior interchange.

**COC duty officer** (after_approval, escalation broadcast)

> حادث INC-1002 تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعطيات: مركبتان، دخان 5.3 %/م (تنبيه 4)، ازدحام (22 مركبة). المسار: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. المطلوب: بث إشعار تصعيد المستوى 2 - المدينة (KB-04 §4.1، ثقة عالية 92%) لتفعيل خلية تنسيق مشتركة بضباط اتصال، وتنفيذ تحويلات التقاطع أ، والتحقق الجوي بالمراقبة فقط.
>
> INC-1002 Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke 5.3 %/m (alert 4), heavy congestion (22 vehicles). Approach: from the north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Broadcast Level 2 - City escalation notice (KB-04 §4.1, confidence High 92%) activating multi-agency coordination cell with liaison officers, INT-A diversions, and observe-only drone verification.

**Drone unit** (after_approval, notification)

> حادث INC-1002 تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (92%). الموقع: التقاطع أ - طريق الملك فهد / طريق الملك عبدالله (24.7413, 46.6578). المعطيات: مركبتان، دخان 5.3 %/م (تنبيه 4)، ازدحام شديد (22 مركبة). المسار: من الشمال الغربي (عكس اتجاه الريح). الجهات المستجيبة: الهلال الأحمر، الدفاع المدني، المرور. المطلوب: إرسال أقرب طائرة مسيرة للتحقق الجوي بالمراقبة فقط على ارتفاع 60 مترا فأعلى دون الهبوط فوق المستجيبين ودون تحديد هوية الأفراد.
>
> INC-1002 Multi-vehicle collision. Severity: High, Confidence: High (92%). Location: Intersection A - King Fahd Rd / King Abdullah Rd (24.7413, 46.6578). Known: 2 vehicles involved, smoke 5.3 %/m (alert 4), heavy congestion (22 vehicles). Approach: from the north-west (upwind). Responding: Red Crescent, Civil Defense, Traffic Police. Action: Deploy nearest drone for observe-only aerial verification at 60 m or higher, with no descent over responders and no individual identification.

## Drafts not sent
- Drone unit (notification): not approved

## Public advisory
تنبيه مروري: يرجى تجنب التقاطع أ (طريق الملك فهد / طريق الملك عبدالله) بسبب ازدحام مروري شديد وإغلاقات في المسارات. الطرق البديلة: للمتجه شمالا عبر طريق الملك فهد الخروج مبكرا عند شارع التخصصي باتجاه الدائري الشمالي، وللمتجه شرقا عبر طريق الملك عبدالله سلوك شارع العليا شمالا إلى طريق الإمام سعود بن عبدالعزيز، وللمتجه غربا عبر طريق الملك عبدالله سلوك شارع التخصصي جنوبا.

Traffic advisory: Avoid Intersection A (King Fahd Rd / King Abdullah Rd) due to heavy traffic congestion and lane closures. Alternative routes: Northbound on King Fahd Rd exit early at Al Takhassusi St toward Northern Ring Rd; eastbound on King Abdullah Rd use Olaya St northbound to Imam Saud bin Abdulaziz Rd; westbound on King Abdullah Rd use Al Takhassusi St southbound.

## VMS
```
حادث مروري
الملك فهد/عبدالله
اسلك طرقا بديلة

TRAFFIC INCIDENT
KING FAHD/ABDULLAH
USE ALT ROUTES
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
- **KB-03 §4.1** KB-03 Environmental Hazard and Aerial Verification Protocol > 4. Responders: "**Smoke or CO above alert threshold**: notify Civil Defense to investigate the source and the environment authority (National Center for Environmental Complianc..."
- **KB-03 §4.2** KB-03 Environmental Hazard and Aerial Verification Protocol > 4. Responders: "**Smoke near a road with traffic impact**: follow KB-01 section 4.3 (collision with fire or smoke)...."
- **KB-01 §10.2** KB-01 Traffic Incident Response Procedures > 10. When diversion is required: "A diversion plan shall be activated for any collision, vehicle fire or road obstruction classified High or Critical under KB-02...."
- **KB-01 §11.4** KB-01 Traffic Incident Response Procedures > 11. Choosing the diversion route: "Heavy vehicles (more than 3.5 tonnes) shall be diverted at the previous major interchange, not at the last exit before the scene...."
- **KB-02 §2.2** KB-02 Emergency Escalation Guide > 2. Notification rules: "**High severity and above**: the COC duty officer must always be notified, regardless of the incident type. The notification shall include the recommended actio..."
- **KB-02 §4.1** KB-02 Emergency Escalation Guide > 4. Timelines: "Notification of the COC duty officer for High severity: within 2 minutes of classification...."
- **KB-02 §5.2** KB-02 Emergency Escalation Guide > 5. Duty-officer approval: "The duty officer may approve, modify (for example change severity) or reject the recommended escalation. The decision, the officer's identity and a short justif..."
- **KB-02 §3.3** KB-02 Emergency Escalation Guide > 3. Escalation levels: "**Level 2 - City**: the COC activates a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent and Civil Defense. Applies to Hig..."
- **KB-04 §4.2** KB-04 Responder and Public Messaging Standard > 4. Escalation notices: "An escalation notice at High severity or above is broadcast to partner agencies only after duty-officer approval (KB-02 section 5.1). The notice records the app..."
- **KB-01 §3.4** KB-01 Traffic Incident Response Procedures > 3. Detection and verification: "The city drone unit flies a continuous patrol of traffic hotspots and streams video at all times. Every newly opened incident of Medium severity or above is rec..."
- **KB-03 §10.1** KB-03 Environmental Hazard and Aerial Verification Protocol > 10. Tasking and authorisation: "Every newly opened incident of Medium severity or above is recommended for aerial verification. The recommendation appears on the operator console with the inci..."
- **KB-03 §14.1** KB-03 Environmental Hazard and Aerial Verification Protocol > 14. Drone privacy and data handling: "Drone video is used only for incident verification. It is not used for identification of individuals or for enforcement...."
- **KB-02 §10.2** KB-02 Emergency Escalation Guide > 10. Severity criteria > 10.2 High: "An incident is High, unless it is Critical, when any of the following holds:
- The incident type is a multi-vehicle collision, a vehicle fire, or a pedestrian s..."

_Language model: 5 calls (0 failed), 49.9 s in total, models gemini-4-hydrogen; policy check passed on attempt 1._