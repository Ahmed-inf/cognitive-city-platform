# INC-1042: Multi-vehicle collision

**Location:** Citizen GPS on King Fahd Rd northbound, south of Intersection A  
**Severity:** High  
**Confidence:** 95% (High)  
**Status:** active

Secondary two-vehicle rear-end collision (INC-1042) on King Fahd Rd northbound south of Intersection A at the tail of the stationary queue from INC-1041 (1013 m north); airbags deployed with no casualties, trapped persons, or fire/smoke reported (95% High confidence). Alerted at once: Saudi Red Crescent (997), Traffic Police (993). Notified: Traffic Management Centre, COC duty officer. Sent after the duty officer's decision: diversion, escalation broadcast. Approved, but the drone could not fly: drone verification.

## Why this severity
- KB-02 §10.2: multi vehicle collision is High by default
- Planner: Multi-vehicle collision (2 vehicles, airbags deployed) on King Fahd Rd northbound south of Intersection A is High by default under KB-02 §10.2 and KB-05 §5.1; no fire, smoke, casualties, or trapped persons are reported to warrant Critical.

## Evidence
| Time (AST) | Source | Read by | Observation | Relation |
|---|---|---|---|---|
| 11:49:08 | citizen:citizen-app | llm_text | A car crashed into the back of stopped traffic on King Fahd Road northbound south of Intersection A, causing a | direct |
| 11:49:38 | camera:cam-kfr-n-07 | rule | Fast vehicle stopped in contact with the last vehicle of a stationary queue | direct |

Confidence 95%: log-odds evidence fusion with documented source reliabilities (KB-02 §12). Contributions (log-odds): citizen:citizen-app direct +2.00, camera:cam-kfr-n-07 direct +2.23

## Linked incidents
- **INC-1041** (cause): A two-car crash 1013 m north at Intersection A occurred ~7.5 minutes earlier and blocked northbound lanes, creating the stationary queue into which INC-1042 collided.

Investigation tools used: nearby_events, traffic_flow, weather

## Recommended actions
| # | Action | Responder | Status | Policy |
|---|---|---|---|---|
| 1 | Dispatch Saudi Red Crescent EMS (997) from Red Crescent Station - Al Olaya to King Fahd Rd northbound south of Intersection A, approaching from the north-west, for medical triage and transport to Olaya Medical Complex if injuries are identified. | Saudi Red Crescent (997) | sent | KB-01 §4.1, KB-02 §5.1, KB-04 §3.1 |
| 2 | Dispatch Traffic Police (993) from Traffic Police - North Sector to King Fahd Rd northbound south of Intersection A, approaching from the north-west, to secure the two-vehicle collision scene and coordinate traffic control with INC-1041. | Traffic Police (993) | sent | KB-01 §4.1, KB-02 §5.1, KB-04 §3.1 |
| 3 | Notify Traffic Management Centre to adjust traffic signals along King Fahd Rd northbound south of Intersection A, manage traffic flow behind the INC-1041 queue, and keep upstream VMS warnings active until the queue has cleared. | Traffic Management Centre | sent | KB-01 §4.1, KB-01 §7.2 |
| 4 | Recommend duty-officer approval to activate a diversion plan for King Fahd Rd northbound upstream of the scene south of Intersection A (no pre-approved diversion on file), diverting heavy vehicles over 3.5 tonnes at the previous major interchange rather than the last exit. | Traffic Management Centre | sent after approval | KB-01 §10.2, KB-01 §11.4 |
| 5 | Notify the COC duty officer within 2 minutes of classification regarding High-severity multi-vehicle collision INC-1042 (95% High confidence) on King Fahd Rd northbound south of Intersection A with all recommended actions for review and approval. | COC duty officer | sent | KB-02 §2.2, KB-02 §4.1, KB-02 §5.2 |
| 6 | Recommend duty-officer approval to initiate Level 2 City escalation by activating a COC multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent, and Civil Defense and broadcasting the escalation notice to partner agencies. | COC duty officer | sent after approval | KB-02 §3.3, KB-02 §5.1, KB-04 §4.2 |
| 7 | Recommend tasking the nearest available unit from the Drone Unit to King Fahd Rd northbound south of Intersection A for observe-only aerial verification at 60 metres or higher with no descent over responders to verify lane blockage and queue extent. | Drone unit | not_flown | KB-03 §10.1, KB-01 §3.4, KB-03 §14.1 |

## Duty officer decision
approve by COC duty officer (demo): Approved; queue protection on King Fahd Rd northbound.
Drone not flown: drone-tello-01 is already on a flight.

## Messages sent
**Saudi Red Crescent (997)** (immediate, dispatch)

> INC-1042 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | Citizen GPS on King Fahd Rd northbound, south of Intersection A (24.7327, 46.6611) | عدد المركبات: 2 | جهات مستجيبة أخرى: المرور (993) | المطلوب: الفرز الطبي ونقل المصابين
>
> INC-1042 | Multi-vehicle collision | HIGH, confidence High | Citizen GPS on King Fahd Rd northbound, south of Intersection A (24.7327, 46.6611) | 2 vehicles involved | Also responding: Traffic Police (993) | Requested: EMS triage and transport

**Traffic Police (993)** (immediate, dispatch)

> INC-1042 | تصادم متعدد المركبات | الخطورة: عالية، الثقة: عالية | Citizen GPS on King Fahd Rd northbound, south of Intersection A (24.7327, 46.6611) | عدد المركبات: 2 | جهات مستجيبة أخرى: هيئة الهلال الأحمر السعودي (997) | المطلوب: تأمين الموقع وتنظيم حركة المرور
>
> INC-1042 | Multi-vehicle collision | HIGH, confidence High | Citizen GPS on King Fahd Rd northbound, south of Intersection A (24.7327, 46.6611) | 2 vehicles involved | Also responding: Saudi Red Crescent (997) | Requested: secure the scene and control traffic

**Traffic Management Centre** (automatic, notification)

> بلاغ INC-1042 حادث تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (95%). الموقع: طريق الملك فهد باتجاه الشمال، جنوب التقاطع أ (24.7327, 46.6611). المعطيات: تصادم خلفي ثانوي لمركبتين في ذيل طابور INC-1041 (1013 م شمالاً) دون احتجاز أو حريق. المسار: الوصول من الجنوب على طريق الملك فهد شمالاً مع الانتباه للطابور المتوقف. الجهات المشاركة: الهلال الأحمر، شرطة المرور. المطلوب: تعديل الإشارات المرورية على طريق الملك فهد شمالاً جنوب التقاطع أ، وإدارة التدفق خلف طابور INC-1041، وإبقاء تحذيرات اللوحات الإرشادية نشطة حتى زوال الازدحام.
>
> INC-1042 Multi-vehicle collision. Severity: High, Confidence: High (95%). Location: King Fahd Rd NB, south of Intersection A (24.7327, 46.6611). Known: 2 vehicles in secondary rear-end collision at tail of INC-1041 queue (1013 m north); no entrapment or fire reported. Approach: From south upstream on King Fahd Rd NB; expect queue. Responding: Red Crescent, Traffic Police. Action: Adjust signals on King Fahd Rd NB south of Intersection A, manage flow behind INC-1041 queue, and keep upstream VMS warnings active until queue clears.

**COC duty officer** (automatic, notification)

> بلاغ INC-1042 حادث تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (95%). الموقع: طريق الملك فهد باتجاه الشمال، جنوب التقاطع أ (24.7327, 46.6611). المعطيات: تصادم خلفي ثانوي لمركبتين في ذيل طابور INC-1041 (1013 م شمالاً) دون احتجاز أو حريق. المسار: الوصول من الجنوب على طريق الملك فهد شمالاً مع الانتباه للطابور المتوقف. الجهات المشاركة: الهلال الأحمر، شرطة المرور. المطلوب: إشعار فوري خلال دقيقتين من التصنيف بشأن الحادث عالي الخطورة INC-1042 مع الإجراءات الموصى بها لمراجعة ضابط المناوبة.
>
> INC-1042 Multi-vehicle collision. Severity: High, Confidence: High (95%). Location: King Fahd Rd NB, south of Intersection A (24.7327, 46.6611). Known: 2 vehicles in secondary rear-end collision at tail of INC-1041 queue (1013 m north); no entrapment or fire reported. Approach: From south upstream on King Fahd Rd NB; expect queue. Responding: Red Crescent, Traffic Police. Action: Immediate notification within 2 minutes of classification for High-severity incident INC-1042 with recommended response actions submitted for duty-officer review.

**Traffic Management Centre** (after_approval, notification)

> بلاغ INC-1042 حادث تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (95%). الموقع: طريق الملك فهد باتجاه الشمال، جنوب التقاطع أ (24.7327, 46.6611). المعطيات: تصادم خلفي ثانوي لمركبتين في ذيل طابور INC-1041 (1013 م شمالاً) دون احتجاز أو حريق. المسار: الوصول من الجنوب على طريق الملك فهد شمالاً مع الانتباه للطابور المتوقف. الجهات المشاركة: الهلال الأحمر، شرطة المرور. المطلوب: تفعيل خطة تحويل مروري على طريق الملك فهد شمالاً قبل الموقع جنوب التقاطع أ، وتحويل المركبات الثقيلة فوق 3.5 طن عند التقاطع الرئيسي السابق بدلاً من المخرج الأخير.
>
> INC-1042 Multi-vehicle collision. Severity: High, Confidence: High (95%). Location: King Fahd Rd NB, south of Intersection A (24.7327, 46.6611). Known: 2 vehicles in secondary rear-end collision at tail of INC-1041 queue (1013 m north); no entrapment or fire reported. Approach: From south upstream on King Fahd Rd NB; expect queue. Responding: Red Crescent, Traffic Police. Action: Activate diversion plan on King Fahd Rd NB upstream south of Intersection A, diverting heavy vehicles over 3.5 tonnes at the previous major interchange rather than the last exit.

**COC duty officer** (after_approval, escalation broadcast)

> بلاغ INC-1042 حادث تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (95%). الموقع: طريق الملك فهد شمالاً، جنوب التقاطع أ (24.7327, 46.6611). المعطيات: تصادم خلفي ثانوي لمركبتين في ذيل طابور INC-1041 (1013 م شمالاً) دون احتجاز أو حريق. المسار: الوصول من الجنوب على طريق الملك فهد شمالاً. الجهات المشاركة: الهلال الأحمر، شرطة المرور. المطلوب: تفعيل تصعيد المدينة للمستوى 2 (KB-04 §4.1، ثقة 95%): تشغيل خلية تنسيق مركز العمليات بضباط ارتباط من المرور والهلال الأحمر والدفاع المدني، وتنفيذ التحويل والتحقق بالدرون، وبث الإشعار.
>
> INC-1042 Multi-vehicle collision. Severity: High, Confidence: High (95%). Location: King Fahd Rd NB, south of Intersection A (24.7327, 46.6611). Known: 2-vehicle secondary rear-end collision at tail of INC-1041 queue (1013 m north); no entrapment or fire. Approach: Upstream from south on King Fahd Rd NB. Responding: Red Crescent, Traffic Police. Action: Initiate Level 2 City escalation (KB-04 §4.1, 95% confidence): activate COC cell with Traffic Police, Red Crescent, and Civil Defense liaisons, apply diversion and drone verification, and broadcast notice.

**Drone unit** (after_approval, notification)

> بلاغ INC-1042 حادث تصادم متعدد المركبات. الخطورة: عالية، الثقة: عالية (95%). الموقع: طريق الملك فهد شمالاً، جنوب التقاطع أ (24.7327, 46.6611). المعطيات: تصادم خلفي ثانوي لمركبتين في ذيل طابور INC-1041 (1013 م شمالاً) دون احتجاز أو حريق. المسار: الوصول من الجنوب على طريق الملك فهد شمالاً. الجهات المشاركة: الهلال الأحمر، شرطة المرور. المطلوب: توجيه أقرب وحدة درون متاحة إلى الموقع للتحقق الجوي بالمراقبة فقط على ارتفاع 60 متراً فأعلى دون النزول فوق المستجيبين، للتحقق من انسداد المسارات وامتداد الطابور.
>
> INC-1042 Multi-vehicle collision. Severity: High, Confidence: High (95%). Location: King Fahd Rd NB, south of Intersection A (24.7327, 46.6611). Known: 2-vehicle secondary rear-end collision at tail of INC-1041 queue (1013 m north); no entrapment or fire. Approach: Upstream from south on King Fahd Rd NB. Responding: Red Crescent, Traffic Police. Action: Task nearest available drone unit to scene for observe-only aerial verification at 60 m or higher with no descent over responders to verify lane blockage and queue extent.

## Drafts not sent
- Drone unit (notification): not approved

## Public advisory
تنبيه مروري: يُتوقع ازدحام شديد وإغلاق جزئي للمسارات على طريق الملك فهد باتجاه الشمال جنوب التقاطع أ بسبب حادث مروري. يُنصح السائقون بالخروج قبل التقاطع أ واستخدام الطرق البديلة الموازية، مع تحويل المركبات الثقيلة عند التقاطع الرئيسي السابق.

Traffic advisory: Expect heavy delays and lane closures on King Fahd Rd northbound south of Intersection A due to a traffic incident. Motorists are advised to exit before Intersection A and use alternative parallel routes; heavy vehicles should divert at the previous major interchange.

## VMS
```
حادث مروري أمامكم
الملك فهد شمالا
اسلك طريقا بديلا

INCIDENT AHEAD
KING FAHD RD NB
SEEK ALT ROUTE
```

## Supporting sources
- **KB-01 §4.1** KB-01 Traffic Incident Response Procedures > 4. Mandatory responders by incident type: "**Multi-vehicle collision**: dispatch Saudi Red Crescent Authority (emergency medical services, 997), Traffic Police (993) and notify the Traffic Management Cen..."
- **KB-02 §5.1** KB-02 Emergency Escalation Guide > 5. Duty-officer approval: "Escalations at High severity or above require confirmation by the COC duty officer before the escalation notification is broadcast to partner agencies. Life-sav..."
- **KB-04 §3.1** KB-04 Responder and Public Messaging Standard > 3. Responder alerts: "A responder alert contains, in this order:
- incident identifier and type;
- severity and confidence band;
- location: name, road and direction, and coordinates..."
- **KB-01 §7.2** KB-01 Traffic Incident Response Procedures > 7. Clearance and recovery: "Secondary incident risk is highest within 30 minutes after the primary incident; VMS warnings shall remain active until the queue has cleared...."
- **KB-01 §10.2** KB-01 Traffic Incident Response Procedures > 10. When diversion is required: "A diversion plan shall be activated for any collision, vehicle fire or road obstruction classified High or Critical under KB-02...."
- **KB-01 §11.4** KB-01 Traffic Incident Response Procedures > 11. Choosing the diversion route: "Heavy vehicles (more than 3.5 tonnes) shall be diverted at the previous major interchange, not at the last exit before the scene...."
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

_Language model: 6 calls (0 failed), 60.1 s in total, models gemini-4-hydrogen; policy check passed on attempt 1._