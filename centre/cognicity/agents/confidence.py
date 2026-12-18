"""Confidence as evidence fusion, not the model's opinion of itself (KB-02 §12.1, KB-05 §2.4).

    logit(p) = logit(prior) + Σ  weight_i · relation_i · (logit(reliability_i) − logit(prior))

- reliability_i: how often a source of that type is right when it reports an incident
  (a documented prior, not fitted: we have no labelled Riyadh incidents);
- relation_i:    +1 direct report, +0.35 consistent but indirect, −1 conflicting, and −0.35
  not observed: a sensor or camera the investigation looked up that should show the incident's
  effects and does not. Absence of a sign weakens a report without disproving it, so it weighs
  as much as an indirect confirmation, not as a contradiction
  (the Investigation agent labels each piece of evidence; code does the arithmetic);
- weight_i:      1, 1/2, 1/4 ... for repeated events from the same source, so one camera
  firing three times does not count as three independent witnesses (KB-01 §2.3).

Bands follow KB-02 §12.2. What this number is: an evidence-weighted score with stated
assumptions. What it is not: a calibrated probability (that needs labelled outcomes).
"""

import math

PRIOR = 0.20
RELIABILITY = {
    ("camera", "rule"): 0.70,
    ("camera", "llm_vision"): 0.85,
    ("drone", "rule"): 0.85,
    ("drone", "llm_vision"): 0.90,
    ("sensor", "rule"): 0.80,
    ("dispatch", "llm_text"): 0.80,
    ("citizen", "llm_text"): 0.65,
}
RELATION = {"direct": 1.0, "consistent": 0.35, "conflicting": -1.0, "not_observed": -0.35}


def _logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def band(score: float) -> str:
    return "High" if score >= 0.85 else "Medium" if score >= 0.60 else "Low"


def fuse(evidence: list[dict], observations: dict[str, dict], readings: list[dict] = ()) -> dict:
    """evidence: [{event_id, relation}], observations: event_id -> Observation dict,
    readings: [{source, source_type, relation}] looked up by the investigation's tools."""
    total = _logit(PRIOR)
    seen_sources: dict[str, int] = {}
    contributions = []
    looked_up = [
        (
            {"event_id": None, "relation": r["relation"], "why": r.get("why", "")},
            {"source_type": r["source_type"], "source_id": r["source"], "method": "reading"},
        )
        for r in readings
    ]
    for e, obs in [(e, observations.get(e["event_id"])) for e in evidence] + looked_up:
        if obs is None:
            continue
        method = "rule" if obs["method"] == "reading" else obs["method"]
        rel = RELIABILITY.get((obs["source_type"], method), 0.6)
        if obs.get("uncertain"):
            rel = min(rel, 0.6)
        n = seen_sources.get(obs["source_id"], 0)
        seen_sources[obs["source_id"]] = n + 1
        weight = 0.5**n
        delta = weight * RELATION[e["relation"]] * (_logit(rel) - _logit(PRIOR))
        total += delta
        contributions.append(
            {
                "event_id": e["event_id"],
                "source": f"{obs['source_type']}:{obs['source_id']}",
                "method": obs["method"],
                "relation": e["relation"],
                "reliability": rel,
                "weight": weight,
                "delta_logit": round(delta, 3),
                **({"why": e["why"]} if e.get("why") else {}),
            }
        )
    score = round(1 / (1 + math.exp(-total)), 3)
    return {
        "score": score,
        # from the stored score, rounded half up like the console (Math.round), so 0.875 is 88 everywhere
        "percent": math.floor(score * 100 + 0.5),
        "band": band(score),
        "prior": PRIOR,
        "contributions": contributions,
        "method": "log-odds evidence fusion with documented source reliabilities (KB-02 §12)",
    }
