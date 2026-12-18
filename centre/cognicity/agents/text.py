"""Labels in English and Arabic, and the fixed-field alert template (KB-04 section 3).

Life-saving dispatch uses this template, not the LLM: it goes out immediately (KB-02 5.1)
and its required fields are guaranteed by construction.
"""

TYPE = {
    "multi_vehicle_collision": ("Multi-vehicle collision", "تصادم متعدد المركبات"),
    "single_vehicle_collision": ("Single-vehicle collision", "حادث مركبة واحدة"),
    "vehicle_fire": ("Vehicle fire", "حريق مركبة"),
    "pedestrian_struck": ("Pedestrian struck", "دهس مشاة"),
    "pedestrian_on_road": ("Pedestrian on carriageway", "مشاة على الطريق"),
    "road_obstruction": ("Road obstruction", "عائق على الطريق"),
    "traffic_congestion": ("Traffic congestion", "ازدحام مروري"),
    "hazardous_smoke": ("Hazardous smoke", "دخان خطر"),
    "dust_storm": ("Dust storm", "عاصفة غبارية"),
    "false_alarm": ("False alarm", "إنذار كاذب"),
    "unknown": ("Unclassified incident", "حادث غير مصنف"),
}
SEVERITY = {"Low": "منخفضة", "Medium": "متوسطة", "High": "عالية", "Critical": "حرجة"}
BAND = {"High": "عالية", "Medium": "متوسطة", "Low": "منخفضة"}
COMPASS_AR = {
    "north": "الشمال",
    "north-east": "الشمال الشرقي",
    "east": "الشرق",
    "south-east": "الجنوب الشرقي",
    "south": "الجنوب",
    "south-west": "الجنوب الغربي",
    "west": "الغرب",
    "north-west": "الشمال الغربي",
}
RESPONDER = {
    "red_crescent": ("Saudi Red Crescent (997)", "هيئة الهلال الأحمر السعودي (997)"),
    "civil_defense": ("Civil Defense (998)", "الدفاع المدني (998)"),
    "traffic_police": ("Traffic Police (993)", "المرور (993)"),
    "traffic_management": ("Traffic Management Centre", "مركز إدارة الحركة المرورية"),
    "coc_duty_officer": ("COC duty officer", "الضابط المناوب في مركز العمليات"),
    "district_coordinator": ("District coordinator", "منسق البلدية الفرعية"),
    "emergency_director": ("Emergency management director", "مدير إدارة الطوارئ"),
    "environment_authority": ("Environment authority (NCEC)", "المركز الوطني للرقابة على الالتزام البيئي"),
    "drone_unit": ("Drone unit", "وحدة الطائرات المسيرة"),
    "public_information": ("Public information", "الإعلام العام"),
}


def type_en(t: str) -> str:
    return TYPE.get(t, (t, t))[0]


def responder_en(r: str) -> str:
    return RESPONDER.get(r, (r, r))[0]


# What each life-saving agency is asked to do (KB-04 §7.1: "Requested: EMS triage and transport").
# Fixed text, so the alert is complete and correct in both languages without a model.
REQUESTED = {
    "red_crescent": ("EMS triage and transport", "الفرز الطبي ونقل المصابين"),
    "civil_defense": (
        "fire and rescue: find and control the smoke source",
        "الإطفاء والإنقاذ: تحديد مصدر الدخان والسيطرة عليه",
    ),
    "traffic_police": ("secure the scene and control traffic", "تأمين الموقع وتنظيم حركة المرور"),
}


def alert(
    *,
    incident_id: str,
    incident_type: str,
    severity: str,
    band: str,
    location: dict,
    facts_en: list[str],
    facts_ar: list[str],
    approach: str | None,
    others: list[str],
    responder: str,
) -> tuple[str, str]:
    """A responder alert in KB-04 §3.1 order: id and type; severity and confidence; location
    with coordinates; what is known; best approach; other agencies; the requested action.
    Returns (english, arabic); Arabic is shown first (KB-04 §2.1)."""
    coords = f"{location['lat']:.4f}, {location['lon']:.4f}"
    req_en, req_ar = REQUESTED.get(responder, ("respond as per procedure", "الاستجابة وفق الإجراءات"))
    en = " | ".join(
        p
        for p in [
            f"{incident_id} | {type_en(incident_type)}",
            f"{severity.upper()}, confidence {band}" + (" (verification pending)" if band == "Low" else ""),
            f"{location['name']} ({coords})",
            ", ".join(facts_en) or "details pending",
            f"Approach from the {approach} (upwind)" if approach else "",
            "Also responding: " + ", ".join(responder_en(o) for o in others) if others else "",
            f"Requested: {req_en}",
        ]
        if p
    )
    ar = " | ".join(
        p
        for p in [
            f"{incident_id} | {TYPE.get(incident_type, ('', incident_type))[1]}",
            f"الخطورة: {SEVERITY.get(severity, severity)}، الثقة: {BAND.get(band, band)}"
            + (" (بانتظار التحقق)" if band == "Low" else ""),
            f"{location.get('name_ar') or location['name']} ({coords})",
            "، ".join(facts_ar) or "التفاصيل قيد التحديث",
            f"الاقتراب من جهة {COMPASS_AR.get(approach, approach)} (عكس اتجاه الريح)" if approach else "",
            "جهات مستجيبة أخرى: " + "، ".join(RESPONDER.get(o, ("", o))[1] for o in others) if others else "",
            f"المطلوب: {req_ar}",
        ]
        if p
    )
    return en[:600], ar[:600]


def stand_down(*, incident_id: str, was: dict, now: dict, at: str, responder: str) -> tuple[str, str]:
    """A stand-down (KB-04 §8.1, KB-02 §7.2): the incident id, the time and the reason, sent to
    an agency that was alerted and is no longer needed. Fixed text, like the alert.
    Returns (english, arabic)."""
    was_en = f"{type_en(was['incident_type'])} ({was['severity']})"
    now_en = f"{type_en(now['incident_type'])} ({now['severity']})"
    was_ar = f"{TYPE.get(was['incident_type'], ('', was['incident_type']))[1]} ({SEVERITY.get(was['severity'], was['severity'])})"
    now_ar = f"{TYPE.get(now['incident_type'], ('', now['incident_type']))[1]} ({SEVERITY.get(now['severity'], now['severity'])})"
    en = (
        f"{incident_id} | STAND DOWN | {at} | {was_en} reclassified as {now_en} by the COC duty "
        f"officer after verification | {responder_en(responder)}: no longer required for this incident"
    )
    ar = (
        f"{incident_id} | إلغاء الاستجابة | {at} | أعاد الضابط المناوب تصنيف {was_ar} إلى {now_ar} "
        f"بعد التحقق | {RESPONDER.get(responder, ('', responder))[1]}: لم تعد مطلوبة لهذا الحادث"
    )
    return en[:600], ar[:600]


def facts(
    *,
    vehicles: int | None,
    fire_or_smoke: bool,
    casualties: bool,
    trapped: bool = False,
    smoke: tuple[float, float] | None = None,
    co_ppm: float | None = None,
) -> tuple[list[str], list[str]]:
    """'What is known' (KB-04 §3.1): vehicles, persons, hazards. No names or medical details (§2.5)."""
    en, ar = [], []
    if vehicles:
        en.append(f"{vehicles} vehicles involved")
        ar.append(f"عدد المركبات: {vehicles}")
    if fire_or_smoke:
        en.append("smoke reported")
        ar.append("بلاغ عن دخان")
    if smoke:
        en.append(f"roadside sensor smoke {smoke[0]:g} %/m (alert {smoke[1]:g})")
        ar.append(f"مستشعر الطريق: دخان {smoke[0]:g} %/م (حد التنبيه {smoke[1]:g})")
    if co_ppm is not None and co_ppm >= 35:
        en.append(f"CO {co_ppm:g} ppm: keep 50 m without breathing apparatus")
        ar.append(f"أول أكسيد الكربون {co_ppm:g} جزء في المليون: الابتعاد 50 م دون أجهزة تنفس")
    if casualties:
        en.append("possible injuries")
        ar.append("احتمال وجود إصابات")
    if trapped:
        en.append("persons may be trapped")
        ar.append("احتمال وجود محتجزين")
    return en, ar
