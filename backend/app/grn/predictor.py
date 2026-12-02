"""Deterministic cytokine → TF → fate screening model."""

from __future__ import annotations

import math
from typing import Iterable

from app.grn.catalog import (
    BASELINES,
    CELL_FATES,
    CYTOKINE_BY_SYMBOL,
    DEFAULT_BASELINE,
    EDGES,
    FATE_LABELS,
    PLASTICITY_TFS,
    PROGRAMS,
    STEM_FATE,
)

MODEL_NAME = "fatemap-grn"
MODEL_VERSION = "1.0.0"


def hill(dose: float, ec50: float, n: float) -> float:
    if dose <= 0 or ec50 <= 0:
        return 0.0
    x = (dose / ec50) ** n
    return x / (1.0 + x)


def time_gate(elapsed: float, peak: float, width: float) -> float:
    if elapsed <= 0:
        return 0.0
    gap = math.log1p(elapsed) - math.log1p(peak)
    return math.exp(-(gap * gap) / (2.0 * width * width))


def _matches(token: str, spec: str) -> bool:
    return spec == "*" or token in spec.split("|")


def _clip(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def exposure(dose: dict, readout_h: float) -> tuple[float, float]:
    """Return (elapsed hours of exposure, hours since withdrawal)."""
    start = float(dose["start_h"])
    duration = float(dose["duration_h"])
    if readout_h <= start or dose["dose_ng_ml"] <= 0:
        return 0.0, 0.0
    end = start + duration
    if readout_h <= end:
        return readout_h - start, 0.0
    return duration, readout_h - end


def edge_activity(edge: tuple, dose: dict, readout_h: float, cell_type: str, species: str) -> float:
    _symbol, _tf, _sign, weight, ec50, hill_n, peak, width, cells, species_spec = edge
    if not _matches(cell_type, cells) or not _matches(species, species_spec):
        return 0.0
    elapsed, gap = exposure(dose, readout_h)
    if elapsed <= 0:
        return 0.0
    activity = hill(float(dose["dose_ng_ml"]), ec50, hill_n) * time_gate(elapsed, peak, width)
    if gap > 0:
        activity *= math.exp(-gap / 30.0)
    return weight * activity


def _maintenance_signal(doses: list[dict], readout_h: float, cell_type: str, species: str) -> float:
    by_symbol: dict[str, float] = {}
    for dose in doses:
        elapsed, gap = exposure(dose, readout_h)
        if elapsed <= 0:
            continue
        gate = time_gate(elapsed, 36, 1.5)
        if gap > 0:
            gate *= math.exp(-gap / 30.0)
        symbol = dose["symbol"]
        if symbol == "ACTIVIN_A" and cell_type in {"ESC", "iPSC"} and species == "human":
            low = hill(dose["dose_ng_ml"], 4.0, 1.8)
            high = hill(dose["dose_ng_ml"], 30.0, 1.8)
            signal = low * (1.0 - high) * gate
        elif symbol == "LIF" and species == "mouse" and cell_type in {"ESC", "iPSC"}:
            signal = hill(dose["dose_ng_ml"], 2.0, 1.6) * gate
        elif symbol == "FGF2" and (
            (species == "human" and cell_type in {"ESC", "iPSC"}) or cell_type == "MSC"
        ):
            signal = hill(dose["dose_ng_ml"], 15.0 if cell_type != "MSC" else 5.0, 1.4) * gate
        elif symbol == "PDGFB" and cell_type == "MSC":
            signal = hill(dose["dose_ng_ml"], 4.0, 1.4) * gate
        else:
            signal = 0.0
        by_symbol[symbol] = max(by_symbol.get(symbol, 0.0), signal)
    if not by_symbol:
        return 0.0
    return max(by_symbol.values())


def tf_levels(arm: dict, cell_type: str, species: str) -> dict[str, float]:
    readout = float(arm["readout_h"])
    doses = [dose for dose in arm.get("cytokines", []) if dose["symbol"] in CYTOKINE_BY_SYMBOL]
    levels = dict(BASELINES.get((cell_type, species), {}))
    delta: dict[str, float] = {}
    for edge in EDGES:
        symbol = edge[0]
        tf = edge[1]
        sign = edge[2]
        matched = [dose for dose in doses if dose["symbol"] == symbol]
        if not matched:
            continue
        # Noisy-OR across pulses of the same cytokine, then signed once.
        residual = 1.0
        for dose in matched:
            raw = edge_activity(edge, dose, readout, cell_type, species)
            # edge_activity already includes weight; convert back to a 0–1 pulse
            # by dividing weight so overlapping pulses saturate.
            weight = edge[3]
            pulse = 0.0 if weight == 0 else _clip(raw / weight)
            residual *= 1.0 - pulse
        activity = (1.0 - residual) * edge[3]
        delta[tf] = delta.get(tf, 0.0) + sign * activity
    for tf, change in delta.items():
        base = levels.get(tf, DEFAULT_BASELINE)
        levels[tf] = _clip(base + change)

    if cell_type in {"ESC", "iPSC"}:
        signal = _maintenance_signal(doses, readout, cell_type, species)
        if signal < 0.45:
            loss = 0.58 * (1.0 - math.exp(-readout / 36.0)) * (1.0 - signal / 0.45)
            for tf in ("POU5F1", "SOX2", "NANOG", "KLF4", "ESRRB"):
                if tf in levels or loss > 0:
                    base = levels.get(tf, BASELINES.get((cell_type, species), {}).get(tf, 0.2))
                    levels[tf] = _clip(base - loss)
    return levels


def _program_score(levels: dict[str, float], genes: Iterable[str]) -> float:
    vals = [levels.get(gene, DEFAULT_BASELINE) for gene in genes]
    return sum(vals) / len(vals)


def _softmax(scores: dict[str, float], temperature: float = 0.2) -> dict[str, float]:
    logits = {name: score / temperature for name, score in scores.items()}
    peak = max(logits.values())
    expo = {name: math.exp(value - peak) for name, value in logits.items()}
    total = sum(expo.values()) or 1.0
    return {name: value / total for name, value in expo.items()}


def _entropy(probs: dict[str, float]) -> float:
    n = len(probs)
    if n <= 1:
        return 0.0
    h = 0.0
    for p in probs.values():
        if p > 0:
            h -= p * math.log(p)
    return h / math.log(n)


def predict_arm(arm: dict, cell_type: str, species: str) -> dict:
    levels = tf_levels(arm, cell_type, species)
    fate_names = CELL_FATES[cell_type]
    program_scores = {name: _program_score(levels, PROGRAMS[name]) for name in fate_names}
    probs = _softmax(program_scores)
    ordered = sorted(probs, key=probs.get, reverse=True)
    top = ordered[0]
    stem = STEM_FATE[cell_type]
    stemness = program_scores[stem]
    differentiation = max(program_scores[name] for name in fate_names if name != stem)
    plasticity_tf = _program_score(levels, PLASTICITY_TFS)
    plasticity = _clip(0.62 * plasticity_tf + 0.38 * _entropy(probs))
    if probs[top] > 0.72 and top == stem:
        plasticity *= 0.72
    drivers = _drivers(arm, cell_type, species)
    genes = []
    interesting = set(PLASTICITY_TFS)
    for name in fate_names:
        interesting.update(PROGRAMS[name])
    for tf in sorted(interesting):
        base = BASELINES.get((cell_type, species), {}).get(tf, DEFAULT_BASELINE)
        level = levels.get(tf, base)
        if abs(level - base) < 0.04 and level < 0.2:
            continue
        genes.append(
            {
                "symbol": tf,
                "level": round(level, 4),
                "delta": round(level - base, 4),
            }
        )
    genes.sort(key=lambda item: abs(item["delta"]), reverse=True)
    return {
        "name": arm.get("name") or "Arm",
        "primary": bool(arm.get("primary")),
        "readout_h": arm["readout_h"],
        "top_fate": top,
        "top_probability": round(probs[top], 4),
        "fates": [
            {
                "id": name,
                "label_en": FATE_LABELS[name]["en"],
                "label_fa": FATE_LABELS[name]["fa"],
                "probability": round(probs[name], 4),
                "program_score": round(program_scores[name], 4),
            }
            for name in ordered
        ],
        "scores": {
            "stemness": round(stemness, 4),
            "differentiation": round(differentiation, 4),
            "plasticity": round(plasticity, 4),
        },
        "tfs": genes[:12],
        "drivers": drivers[:4],
    }


def _drivers(arm: dict, cell_type: str, species: str) -> list[dict]:
    readout = float(arm["readout_h"])
    totals: dict[str, dict] = {}
    for dose in arm.get("cytokines", []):
        if dose["symbol"] not in CYTOKINE_BY_SYMBOL:
            continue
        bucket = totals.setdefault(dose["symbol"], {"contribution": 0.0, "targets": set()})
        for edge in EDGES:
            if edge[0] != dose["symbol"]:
                continue
            activity = edge_activity(edge, dose, readout, cell_type, species)
            if activity <= 0.02:
                continue
            bucket["contribution"] += activity
            bucket["targets"].add(edge[1])
    rows = []
    for symbol, bucket in totals.items():
        meta = CYTOKINE_BY_SYMBOL[symbol]
        rows.append(
            {
                "symbol": symbol,
                "name_en": meta["name_en"],
                "name_fa": meta["name_fa"],
                "contribution": round(bucket["contribution"], 4),
                "targets": sorted(bucket["targets"])[:6],
            }
        )
    rows.sort(key=lambda item: item["contribution"], reverse=True)
    return rows


def trajectory(arm: dict, cell_type: str, species: str) -> list[dict]:
    readout = float(arm["readout_h"])
    grid = [12, 24, 48, 72, 96, 168]
    times = sorted({t for t in grid if t <= readout} | {readout})
    points = []
    for t in times:
        snapshot = dict(arm)
        snapshot["readout_h"] = t
        # Keep doses as authored; exposure() respects duration.
        result = predict_arm(snapshot, cell_type, species)
        points.append(
            {
                "t": t,
                "top_fate": result["top_fate"],
                "top_probability": result["top_probability"],
                "stemness": result["scores"]["stemness"],
                "differentiation": result["scores"]["differentiation"],
                "plasticity": result["scores"]["plasticity"],
            }
        )
    return points


def confidence(design: dict, raw_arm: dict, primary: dict) -> float:
    score = 0.56
    cytokines = raw_arm.get("cytokines") or []
    if cytokines and all(item["symbol"] in CYTOKINE_BY_SYMBOL for item in cytokines):
        score += 0.08
    readout = float(raw_arm["readout_h"])
    if 6 <= readout <= 336:
        score += 0.08
    in_range = True
    for dose in cytokines:
        meta = CYTOKINE_BY_SYMBOL.get(dose["symbol"])
        if meta is None or not (meta["min"] <= dose["dose_ng_ml"] <= meta["max"] * 1.5):
            in_range = False
    if cytokines and in_range:
        score += 0.08
    if len(cytokines) > 4:
        score -= 0.04 * (len(cytokines) - 4)
    if primary["top_probability"] >= 0.45:
        score += 0.06
    return round(_clip(score, 0.35, 0.9), 4)


def normalize_design(design: dict) -> dict:
    arms = []
    for raw in design["arms"]:
        arms.append(
            {
                "name": (raw.get("name") or "Arm").strip() or "Arm",
                "primary": bool(raw.get("primary")),
                "readout_h": float(raw["readout_h"]),
                "cytokines": [
                    {
                        "symbol": dose["symbol"].strip().upper(),
                        "dose_ng_ml": float(dose["dose_ng_ml"]),
                        "start_h": float(dose.get("start_h") or 0),
                        "duration_h": float(dose["duration_h"]),
                    }
                    for dose in raw.get("cytokines", [])
                ],
            }
        )
    if not any(arm["primary"] for arm in arms):
        arms[-1]["primary"] = True
    return {
        "cell_type": design["cell_type"],
        "species": design["species"],
        "arms": arms,
    }


def predict_design(design: dict) -> dict:
    design = normalize_design(design)
    arms = [predict_arm(arm, design["cell_type"], design["species"]) for arm in design["arms"]]
    for arm, raw in zip(arms, design["arms"]):
        arm["trajectory"] = trajectory(raw, design["cell_type"], design["species"])
    primary = next(arm for arm in arms if arm["primary"])
    raw_primary = next(arm for arm in design["arms"] if arm["primary"])
    return {
        "model": {"name": MODEL_NAME, "version": MODEL_VERSION},
        "cell_type": design["cell_type"],
        "species": design["species"],
        "arms": arms,
        "primary_arm": primary["name"],
        "top_fate": primary["top_fate"],
        "confidence": confidence(design, raw_primary, primary),
        "disclaimer_en": (
            "Screening prior for assay design. Not a measurement and not a clinical prediction."
        ),
        "disclaimer_fa": (
            "پیشین غربالگری برای طراحی آزمایش است، نه اندازه‌گیری و نه پیش‌بینی بالینی."
        ),
    }


def grn_neighborhood(symbol: str) -> dict:
    symbol = symbol.upper()
    if symbol not in CYTOKINE_BY_SYMBOL:
        raise KeyError(symbol)
    meta = CYTOKINE_BY_SYMBOL[symbol]
    tfs: dict[str, dict] = {}
    for edge in EDGES:
        if edge[0] != symbol:
            continue
        tf = edge[1]
        row = tfs.setdefault(
            tf,
            {"symbol": tf, "sign": edge[2], "weight": edge[3], "fates": []},
        )
        row["weight"] = max(row["weight"], edge[3])
        if edge[2] < 0:
            row["sign"] = -1
    fate_links = []
    for tf, row in tfs.items():
        for fate, genes in PROGRAMS.items():
            if tf in genes and fate not in row["fates"]:
                row["fates"].append(fate)
                fate_links.append({"tf": tf, "fate": fate})
    return {
        "cytokine": meta,
        "regulations": list(tfs.values()),
        "fate_links": fate_links,
    }
