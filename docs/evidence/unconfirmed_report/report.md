# INC-1048: False alarm

**Location:** Intersection B - Olaya St / Prince Mohammed bin Abdulaziz Rd (Tahlia)  
**Severity:** Low  
**Confidence:** 88% (High)  
**Status:** active

INC-1048 at Intersection B (Olaya St / Prince Mohammed bin Abdulaziz Rd (Tahlia)) was reported as a vehicle fire with heavy black smoke, but drone footage, environmental sensors, and traffic flow data confirm normal conditions with no fire, smoke, casualties, or lane blockage, establishing a high-confidence false alarm at Low severity (Level 0). Notified: COC duty officer. Stood down (KB-04 §8.1): Civil Defense (998), Drone unit, Saudi Red Crescent (997), Traffic Management Centre, Traffic Police (993).

## Why this severity
- KB-02 §10.4: no higher criterion applies
- Planner: Classified as Low severity (rule-based minimum under KB-05 §5.1 and KB-02 §10.4) because drone video verification (KB-02 §13.1), normal smoke readings (peak 0.4 %/m), and normal traffic flow disproved the reported vehicle fire.
- Set by the duty officer: Low

## Evidence
| Time (AST) | Source | Read by | Observation | Relation |
|---|---|---|---|---|
| 12:11:36 | citizen:citizen-app | llm_text | A car is on fire at the Tahlia and Olaya junction with lots of black smoke and people running. | conflicting |
| 12:12:41 | drone:drone-tello-01 | llm_vision | Drone footage shows normal nighttime traffic flowing smoothly along the multi-lane road with no collision, obs | direct |

Confidence 88%: log-odds evidence fusion with documented source reliabilities (KB-02 §12). Contributions (log-odds): drone:drone-tello-01 direct +3.58, citizen:citizen-app conflicting -2.00, sensor:env-int-b-01 consistent +0.97, camera:cam-int-b-01 consistent +0.78

Investigation tools used: nearby_events, sensor_history, traffic_flow, weather

## Recommended actions
| # | Action | Responder | Status | Policy |
|---|---|---|---|---|
| 1 | Record INC-1048 at Intersection B (Olaya St / Prince Mohammed bin Abdulaziz Rd (Tahlia)) as a video-verified false alarm at Low severity (Level 0 - None), confirm no emergency dispatch or diversion is required, and maintain standard on-duty monitoring. | COC duty officer | sent | KB-02 §3.1, KB-02 §10.4, KB-02 §13.1 |
| 2 | Confirm reclassification from vehicle fire (High) to false alarm (Low): Classified as Low severity (rule-based minimum under KB-05 §5.1 and KB-02 §10.4) because drone video verification (KB-02 §13.1), normal smoke readings (peak 0.4 %/m), and normal traffic flow disproved the reported vehicle fire. | COC duty officer | approved | KB-05 §4.4, KB-02 §13.1 |

## Duty officer decision
approve by COC duty officer (demo): The drone shows normal traffic and no fire. Confirm the false alarm.

## Messages sent
**COC duty officer** (automatic, notification)

> INC-1048: حريق مركبة. الخطورة: عالية (يقترح التحليل أنه بلاغ كاذب بدرجة منخفضة؛ إعادة التصنيف بانتظار قرار ضابط المناوبة)، الثقة: عالية (88%). الموقع: التقاطع ب - شارع العليا / طريق الأمير محمد بن عبدالعزيز (التحلية) (24.6978, 46.6849). المعلومات: تؤكد لقطات المسيرة والمستشعرات وبيانات المرور أوضاعاً طبيعية دون حريق أو دخان أو إصابات أو إغلاق مسارات. النهج: حركة طبيعية دون تحويلات. الجهات الأخرى المستجيبة: لا يوجد. الإجراء: تسجيله كبلاغ كاذب مؤكد بالفيديو بدرجة خطورة منخفضة (المستوى 0 - لا شيء)، وتأكيد عدم الحاجة لإرسال فرق أو تحويلات، ومواصلة المراقبة.
>
> INC-1048: Vehicle fire. Severity: High (analysis proposes False alarm, Low; reclassification waits for duty officer decision), Confidence: High (88%). Location: Intersection B - Olaya St / Prince Mohammed bin Abdulaziz Rd (Tahlia) (24.6978, 46.6849). Known: Drone, sensors, and traffic data show normal conditions with no fire, smoke, casualties, or blockage. Approach: Normal flow, no diversions. Other agencies: None. Action: Record as video-verified false alarm (Low, Level 0 - None), confirm no dispatch or diversion is needed, and maintain monitoring.

**Civil Defense (998)** (after_approval, stand_down)

> INC-1048 | إلغاء الاستجابة | 12:13:23 | أعاد الضابط المناوب تصنيف حريق مركبة (عالية) إلى إنذار كاذب (منخفضة) بعد التحقق | الدفاع المدني (998): لم تعد مطلوبة لهذا الحادث
>
> INC-1048 | STAND DOWN | 12:13:23 | Vehicle fire (High) reclassified as False alarm (Low) by the COC duty officer after verification | Civil Defense (998): no longer required for this incident

**Drone unit** (after_approval, stand_down)

> INC-1048 | إلغاء الاستجابة | 12:13:23 | أعاد الضابط المناوب تصنيف حريق مركبة (عالية) إلى إنذار كاذب (منخفضة) بعد التحقق | وحدة الطائرات المسيرة: لم تعد مطلوبة لهذا الحادث
>
> INC-1048 | STAND DOWN | 12:13:23 | Vehicle fire (High) reclassified as False alarm (Low) by the COC duty officer after verification | Drone unit: no longer required for this incident

**Saudi Red Crescent (997)** (after_approval, stand_down)

> INC-1048 | إلغاء الاستجابة | 12:13:23 | أعاد الضابط المناوب تصنيف حريق مركبة (عالية) إلى إنذار كاذب (منخفضة) بعد التحقق | هيئة الهلال الأحمر السعودي (997): لم تعد مطلوبة لهذا الحادث
>
> INC-1048 | STAND DOWN | 12:13:23 | Vehicle fire (High) reclassified as False alarm (Low) by the COC duty officer after verification | Saudi Red Crescent (997): no longer required for this incident

**Traffic Management Centre** (after_approval, stand_down)

> INC-1048 | إلغاء الاستجابة | 12:13:23 | أعاد الضابط المناوب تصنيف حريق مركبة (عالية) إلى إنذار كاذب (منخفضة) بعد التحقق | مركز إدارة الحركة المرورية: لم تعد مطلوبة لهذا الحادث
>
> INC-1048 | STAND DOWN | 12:13:23 | Vehicle fire (High) reclassified as False alarm (Low) by the COC duty officer after verification | Traffic Management Centre: no longer required for this incident

**Traffic Police (993)** (after_approval, stand_down)

> INC-1048 | إلغاء الاستجابة | 12:13:23 | أعاد الضابط المناوب تصنيف حريق مركبة (عالية) إلى إنذار كاذب (منخفضة) بعد التحقق | المرور (993): لم تعد مطلوبة لهذا الحادث
>
> INC-1048 | STAND DOWN | 12:13:23 | Vehicle fire (High) reclassified as False alarm (Low) by the COC duty officer after verification | Traffic Police (993): no longer required for this incident

## Supporting sources
- **KB-02 §3.1** KB-02 Emergency Escalation Guide > 3. Escalation levels: "**Level 0 - None**: incident handled by agency on-duty staff. Applies to Low severity...."
- **KB-02 §10.4** KB-02 Emergency Escalation Guide > 10. Severity criteria > 10.4 Low: "All other incidents, including recurring peak-hour congestion, congestion caused by planned events with an active traffic plan, and alarms disproven by video ve..."
- **KB-02 §13.1** KB-02 Emergency Escalation Guide > 13. Severity re-classification: "Severity is re-evaluated on each new corroborating or conflicting event. Upgrades are applied immediately. Downgrades require verification by video or by a fiel..."

_Language model: 5 calls (0 failed), 32.3 s in total, models gemini-4-hydrogen; policy check passed on attempt 1._