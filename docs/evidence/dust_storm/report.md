# INC-1049: Dust storm

**Location:** Northern Ring Rd - Exit 5 (Othman bin Affan Rd)  
**Severity:** High  
**Confidence:** 90% (High)  
**Status:** active

Localized High-severity dust storm (90% confidence) at Northern Ring Rd - Exit 5 (Othman bin Affan Rd) (NRR-E) with PM10 at 710 ug/m3 (peak 740 ug/m3), reduced visibility, and 6 stopped vehicles on cam-nrr-e-01 while regional weather remains clear with 18 km/h north-west winds. Recommend immediate COC duty-officer notification, Level 2 escalation pending duty-officer approval, Environment Authority public advisory, and Traffic Management Centre VMS speed-reduction messaging. Notified: COC duty officer, Traffic Management Centre. Sent after the duty officer's decision: escalation broadcast, public advisory.

## Why this severity
- KB-02 §10.2: PM10 710 µg/m³ (≥ 600)
- Planner: Rule-based minimum severity is High per KB-05 §5.1 and KB-02 §10.2 because sensor env-nrr-e-01 recorded two consecutive PM10 readings over 600 ug/m3 (710 ug/m3, peaking at 740 ug/m3), reducing visibility and slowing traffic on Northern Ring Rd - Exit 5 (NRR-E).

## Evidence
| Time (AST) | Source | Read by | Observation | Relation |
|---|---|---|---|---|
| 12:09:45 | sensor:env-nrr-e-01 | rule | PM10 710 µg/m³, above the 600 µg/m³ visibility-hazard level | direct |
| 12:13:45 | camera:cam-nrr-e-01 | rule | Heavy congestion: 25 vehicles, mean speed 0.19 box-heights/s, visibility visibly reduced | consistent |

Confidence 90%: log-odds evidence fusion with documented source reliabilities (KB-02 §12). Contributions (log-odds): sensor:env-nrr-e-01 direct +2.77, camera:cam-nrr-e-01 consistent +0.78

Investigation tools used: weather, sensor_history, traffic_flow, nearby_events

## Recommended actions
| # | Action | Responder | Status | Policy |
|---|---|---|---|---|
| 1 | Notify the COC duty officer within 2 minutes of High-severity classification for INC-1049 at Northern Ring Rd - Exit 5 (Othman bin Affan Rd) (NRR-E), including recommended actions and 90% (High) classification confidence. | COC duty officer | sent | KB-02 §2.2, KB-02 §4.1 |
| 2 | Recommend Level 2 City escalation broadcast to activate a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent, and Civil Defense for Northern Ring Rd - Exit 5 (Othman bin Affan Rd) (NRR-E), subject to COC duty-officer confirmation prior to broadcast. | COC duty officer | sent after approval | KB-02 §3.3, KB-02 §5.1, KB-04 §4.2 |
| 3 | Recommend the Environment Authority issue a public advisory for a localized dust storm and visibility hazard at Northern Ring Rd - Exit 5 (Othman bin Affan Rd) (NRR-E) eastbound and nearby approaches due to PM10 levels at 710 ug/m3 (above the 600 ug/m3 visibility hazard threshold), subject to duty-officer approval. | Environment authority (NCEC) | sent after approval | KB-03 §4.3, KB-03 §3.4 |
| 4 | Direct the Traffic Management Centre to post speed-reduction messages on variable message signs along Northern Ring Rd eastbound approaching Exit 4 (King Abdulaziz Rd) and Exit 5 (Othman bin Affan Rd) (NRR-E). | Traffic Management Centre | sent | KB-03 §4.3 |

## Duty officer decision
approve by COC duty officer (demo): Advisory and escalation approved; the speed reduction already went to the TMC.

## Messages sent
**COC duty officer** (automatic, notification)

> INC-1049 عاصفة ترابية. الخطورة عالية، الثقة عالية (90%). الموقع: الطريق الدائري الشمالي - مخرج 5 (طريق عثمان بن عفان) (24.7905, 46.6870). المعروف: عاصفة ترابية محلية، PM10 عند 710 ميكروغرام/م3 (ذروة 740)، تدني الرؤية، 6 مركبات متوقفة. المسار: عبر مخرج 4 أو طريق الخدمة. الجهات الأخرى المستجيبة: لا يوجد. الإجراء: إخطار ضابط مناوبة مركز العمليات خلال دقيقتين بتصنيف الخطورة العالية وثقة 90% والتوصية بالتصعيد للمستوى 2 وبيان هيئة البيئة ورسائل خفض السرعة.
>
> INC-1049 Dust storm. Severity High, confidence High (90%). Location: Northern Ring Rd - Exit 5 (Othman bin Affan Rd) (24.7905, 46.6870). Known: Localized dust storm, PM10 710 ug/m3 (peak 740), reduced visibility, 6 stopped vehicles. Approach: via Exit 4 or service road. Other agencies responding: none. Action: Notify COC duty officer within 2 minutes of High-severity classification with 90% confidence and recommended Level 2 escalation, Environment Authority advisory, and TMC VMS speed-reduction messaging.

**Traffic Management Centre** (automatic, notification)

> INC-1049 عاصفة ترابية. الخطورة عالية، الثقة عالية (90%). الموقع: الطريق الدائري الشمالي - مخرج 5 (طريق عثمان بن عفان) (24.7905, 46.6870). المعروف: عاصفة ترابية محلية، PM10 عند 710 ميكروغرام/م3، تدني الرؤية، 6 مركبات متوقفة شرقاً. المسار: عبر مخرج 4 أو طريق الخدمة الموازي. الجهات الأخرى المستجيبة: لا يوجد. الإجراء: عرض رسائل خفض السرعة على اللوحات الإرشادية بالطريق الدائري الشمالي شرقاً قبل مخرج 4 (طريق الملك عبدالعزيز) ومخرج 5 (طريق عثمان بن عفان).
>
> INC-1049 Dust storm. Severity High, confidence High (90%). Location: Northern Ring Rd - Exit 5 (Othman bin Affan Rd) (24.7905, 46.6870). Known: Localized dust storm, PM10 710 ug/m3, reduced visibility, 6 stopped vehicles eastbound. Approach: via Exit 4 or parallel service road. Other agencies responding: none. Action: Post speed-reduction messages on VMS along Northern Ring Rd eastbound approaching Exit 4 (King Abdulaziz Rd) and Exit 5 (Othman bin Affan Rd).

**COC duty officer** (after_approval, escalation broadcast)

> INC-1049 عاصفة ترابية. الخطورة عالية، الثقة عالية (90%). الموقع: الطريق الدائري الشمالي - مخرج 5 (طريق عثمان بن عفان) (24.7905, 46.6870). المعروف: عاصفة ترابية محلية، PM10 عند 710 ميكروغرام/م3، تدني الرؤية، 6 مركبات متوقفة. المسار: عبر مخرج 4 أو طريق الخدمة. الجهات الأخرى المستجيبة: لا يوجد. الإجراء: بث تصعيد المدينة للمستوى 2 (KB-04 §4.1، الثقة عالية 90%) لتفعيل خلية تنسيق متعددة الجهات مع ضباط ارتباط المرور والهلال الأحمر والدفاع المدني وبيان هيئة البيئة ورسائل اللوحات الإرشادية.
>
> INC-1049 Dust storm. Severity High, confidence High (90%). Location: Northern Ring Rd - Exit 5 (Othman bin Affan Rd) (24.7905, 46.6870). Known: Localized dust storm, PM10 710 ug/m3, reduced visibility, 6 stopped vehicles. Approach: via Exit 4 or service road. Other agencies responding: none. Action: Escalation Level 2 City broadcast (KB-04 §4.1, confidence High 90%) to activate multi-agency coordination cell with Traffic Police, Red Crescent, and Civil Defense liaison officers, plus Environment Authority advisory and TMC VMS messaging.

**Environment authority (NCEC)** (after_approval, notification)

> INC-1049 عاصفة ترابية. الخطورة عالية، الثقة عالية (90%). الموقع: الطريق الدائري الشمالي - مخرج 5 (طريق عثمان بن عفان) (24.7905, 46.6870). المعروف: عاصفة ترابية محلية شرقاً، PM10 عند 710 ميكروغرام/م3 (فوق عتبة خطر الرؤية 600)، تدني الرؤية، 6 مركبات متوقفة. المسار: عبر مخرج 4 أو طريق الخدمة. الجهات الأخرى المستجيبة: لا يوجد. الإجراء: إصدار تنبيه عام حول العاصفة الترابية المحلية وخطر تدني الرؤية في الطريق الدائري الشمالي - مخرج 5 شرقاً والطرق المؤدية إليه.
>
> INC-1049 Dust storm. Severity High, confidence High (90%). Location: Northern Ring Rd - Exit 5 (Othman bin Affan Rd) (24.7905, 46.6870). Known: Localized dust storm eastbound, PM10 at 710 ug/m3 (above 600 ug/m3 visibility hazard threshold), reduced visibility, 6 stopped vehicles. Approach: via Exit 4 or service road. Other agencies responding: none. Action: Issue a public advisory for the localized dust storm and visibility hazard at Northern Ring Rd - Exit 5 eastbound and nearby approaches.

## Public advisory
تنبيه مروري: تدني الرؤية وتباطؤ الحركة المرورية على الطريق الدائري الشمالي باتجاه الشرق عند مخرج 5 (طريق عثمان بن عفان). يُرجى من قائدي المركبات المتجهين شرقاً الخروج عند مخرج 4 (طريق الملك عبدالعزيز) والعودة عند مخرج 7، أو استخدام طريق الخدمة الموازي بين مخرج 4 ومخرج 6.

Traffic advisory: Reduced visibility and slowed traffic on Northern Ring Rd eastbound at Exit 5 (Othman bin Affan Rd). Motorists heading eastbound should exit at Exit 4 (King Abdulaziz Rd) and rejoin at Exit 7, or use the parallel service road between Exit 4 and Exit 6.

## Supporting sources
- **KB-02 §2.2** KB-02 Emergency Escalation Guide > 2. Notification rules: "**High severity and above**: the COC duty officer must always be notified, regardless of the incident type. The notification shall include the recommended actio..."
- **KB-02 §4.1** KB-02 Emergency Escalation Guide > 4. Timelines: "Notification of the COC duty officer for High severity: within 2 minutes of classification...."
- **KB-02 §3.3** KB-02 Emergency Escalation Guide > 3. Escalation levels: "**Level 2 - City**: the COC activates a multi-agency coordination cell with liaison officers from Traffic Police, Red Crescent and Civil Defense. Applies to Hig..."
- **KB-02 §5.1** KB-02 Emergency Escalation Guide > 5. Duty-officer approval: "Escalations at High severity or above require confirmation by the COC duty officer before the escalation notification is broadcast to partner agencies. Life-sav..."
- **KB-04 §4.2** KB-04 Responder and Public Messaging Standard > 4. Escalation notices: "An escalation notice at High severity or above is broadcast to partner agencies only after duty-officer approval (KB-02 section 5.1). The notice records the app..."
- **KB-03 §4.3** KB-03 Environmental Hazard and Aerial Verification Protocol > 4. Responders: "**Dust events**: the environment authority issues the public advisory; the Traffic Management Centre posts speed-reduction messages on variable message signs; H..."
- **KB-03 §3.4** KB-03 Environmental Hazard and Aerial Verification Protocol > 3. Thresholds: "**PM10 (dust)**: advisory at 300 micrograms per cubic metre; visibility hazard at 600 micrograms per cubic metre or more. Dust events are common in spring and s..."
- **KB-02 §10.2** KB-02 Emergency Escalation Guide > 10. Severity criteria > 10.2 High: "An incident is High, unless it is Critical, when any of the following holds:
- The incident type is a multi-vehicle collision, a vehicle fire, or a pedestrian s..."

_Language model: 5 calls (0 failed), 49.1 s in total, models gemini-4-hydrogen; policy check passed on attempt 2._