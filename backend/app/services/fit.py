"""SI-2 fit: coverage of stemness, differentiation, and cellular plasticity."""

from __future__ import annotations

import math

from app.grn.catalog import CYTOKINE_BY_SYMBOL, FATE_LABELS, STEM_FATE
from app.grn.predictor import hill


def _clip(value: float, hi: float = 25.0) -> float:
    return max(0.0, min(hi, value))


def _saturated(symbol: str, dose: float) -> float:
    meta = CYTOKINE_BY_SYMBOL.get(symbol)
    if meta is None or dose <= 0:
        return 0.0
    # Catalog typical dose is a practical EC50 stand-in for the rigor check.
    return hill(dose, max(meta["typical"], 0.1), 1.5)


def score_fit(design: dict, prediction: dict) -> dict:
    arms = prediction["arms"]
    primary = next(arm for arm in arms if arm["primary"])
    stem_name = STEM_FATE[prediction["cell_type"]]
    stem_axis = 0.0
    if any(arm["scores"]["stemness"] >= 0.45 for arm in arms):
        stem_axis += 10
    if any(not arm["primary"] for arm in arms):
        stem_axis += 8
    if (design.get("control_description") or "").strip():
        stem_axis += 7
    stem_axis = _clip(stem_axis)

    diff_axis = 0.0
    if primary["top_fate"] != stem_name:
        diff_axis += 10
    runner_up = primary["fates"][1]["probability"] if len(primary["fates"]) > 1 else 0
    if primary["top_probability"] - runner_up >= 0.12:
        diff_axis += 8
    if primary["scores"]["differentiation"] >= 0.4:
        diff_axis += 7
    diff_axis = _clip(diff_axis)

    plast_axis = 0.0
    if any(arm["scores"]["plasticity"] >= 0.28 for arm in arms):
        plast_axis += 9
    if any(24 <= float(arm["readout_h"]) <= 96 for arm in prediction["arms"]):
        plast_axis += 8
    partial = False
    for arm in design["arms"]:
        for dose in arm.get("cytokines", []):
            level = _saturated(dose["symbol"], float(dose["dose_ng_ml"]))
            if 0.25 <= level <= 0.82:
                partial = True
    if partial:
        plast_axis += 8
    plast_axis = _clip(plast_axis)

    rigor = 0.0
    hypothesis = (design.get("hypothesis") or "").strip()
    analysis = (design.get("analysis_plan") or "").strip()
    endpoint = (design.get("primary_endpoint") or "").strip()
    if len(hypothesis) >= 40:
        rigor += 5
    if endpoint:
        rigor += 4
    if len(analysis) >= 40:
        rigor += 4
    modality = design.get("modality") or "unspecified"
    if modality == "scRNA-seq":
        rigor += 6
    elif modality in {"bulk RNA-seq", "flow"}:
        rigor += 3
    if len(design["arms"]) >= 2:
        rigor += 4
    if design.get("cell_type") and design.get("species"):
        rigor += 2
    rigor = _clip(rigor)

    total = round(stem_axis + diff_axis + plast_axis + rigor)
    if total >= 70:
        band = "si2-ready"
    elif total >= 40:
        band = "aligned"
    else:
        band = "exploratory"

    gaps = []
    if stem_axis < 18:
        gaps.append(
            {
                "en": "Add a maintenance control arm so the stemness axis is measured, not assumed.",
                "fa": "یک بازوی کنترل نگهداری اضافه کنید تا محور بن‌سلولی اندازه‌گیری شود، نه فرض.",
            }
        )
    if diff_axis < 18:
        gaps.append(
            {
                "en": "The primary arm does not separate a differentiation fate from the stem state.",
                "fa": "بازوی اصلی سرنوشت تمایزی را از حالت بنیادی جدا نمی‌کند.",
            }
        )
    if plast_axis < 15:
        gaps.append(
            {
                "en": "Plasticity is barely probed. Use a 24–96 h window or a sub-saturating dose.",
                "fa": "پلاستیسیته کم دیده می‌شود. پنجره ۲۴ تا ۹۶ ساعت یا دوز زیر اشباع را در نظر بگیرید.",
            }
        )
    if modality != "scRNA-seq":
        gaps.append(
            {
                "en": "SI-2 alignment expects single-cell transcriptomics as the primary modality.",
                "fa": "انطباق با SI-2 مدالیته اصلی را ترانسکریپتومیکس تک‌سلولی می‌خواهد.",
            }
        )
    if len(hypothesis) < 40 or len(analysis) < 40 or not endpoint:
        gaps.append(
            {
                "en": "Lock a hypothesis, a primary endpoint, and an analysis plan before the run.",
                "fa": "پیش از اجرا فرضیه، پیامد اصلی و برنامه تحلیل را قفل کنید.",
            }
        )

    fate = FATE_LABELS[primary["top_fate"]]
    return {
        "total": total,
        "band": band,
        "theme": {
            "en": "Stemness, Differentiation, Cellular Plasticity",
            "fa": "بن‌سلولی، تمایز، پلاستیسیته سلولی",
        },
        "axes": {
            "stemness": round(stem_axis, 1),
            "differentiation": round(diff_axis, 1),
            "plasticity": round(plast_axis, 1),
            "rigor": round(rigor, 1),
        },
        "primary_fate_en": fate["en"],
        "primary_fate_fa": fate["fa"],
        "gaps": gaps,
        "kpi_note_en": "A fit score is design alignment with SI-2, not prediction accuracy.",
        "kpi_note_fa": "امتیاز انطباق، هم‌راستایی طراحی با SI-2 است نه دقت پیش‌بینی.",
    }


def concordance(predicted: list[dict], observed: dict[str, float]) -> dict:
    pred = {row["id"]: float(row["probability"]) for row in predicted}
    obs_raw = {key: max(0.0, float(value)) for key, value in observed.items()}
    obs_total = sum(obs_raw.values())
    if obs_total <= 0:
        raise ValueError("observed proportions must sum to more than zero")
    obs = {key: value / obs_total for key, value in obs_raw.items()}
    known = set(pred) | set(k for k in obs if k != "other")
    pred_known = sum(pred.get(key, 0.0) for key in known)
    obs_known = sum(obs.get(key, 0.0) for key in known)
    # Put leftover mass on a shared "other" bin so the two distributions both sum to 1.
    pred_full = {key: pred.get(key, 0.0) for key in known}
    pred_full["other"] = max(0.0, 1.0 - pred_known) + pred.get("other", 0.0)
    obs_full = {key: obs.get(key, 0.0) for key in known}
    obs_full["other"] = obs.get("other", 0.0) + max(0.0, 1.0 - obs_known - obs.get("other", 0.0))
    # Renormalize after the other-bin patch.
    for table in (pred_full, obs_full):
        total = sum(table.values()) or 1.0
        for key in list(table):
            table[key] = table[key] / total
    keys = set(pred_full) | set(obs_full)
    tvd = 0.5 * sum(abs(pred_full.get(key, 0.0) - obs_full.get(key, 0.0)) for key in keys)
    dot = sum(pred_full.get(key, 0.0) * obs_full.get(key, 0.0) for key in keys)
    np_ = math.sqrt(sum(v * v for v in pred_full.values()))
    no = math.sqrt(sum(v * v for v in obs_full.values()))
    cosine = dot / (np_ * no) if np_ and no else 0.0
    pred_top = max(pred, key=pred.get)
    obs_top = max(obs, key=obs.get)
    return {
        "concordance": round(1.0 - tvd, 4),
        "cosine": round(cosine, 4),
        "predicted_top": pred_top,
        "observed_top": obs_top,
        "top_match": pred_top == obs_top,
        "kpi": 0.70,
    }
