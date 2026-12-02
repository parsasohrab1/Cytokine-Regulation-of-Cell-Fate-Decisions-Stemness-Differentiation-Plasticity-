"""Acceptance cases for the GRN prior.

These protocols are the same literature patterns encoded in the prior.
The score is a software acceptance test, not a prospective accuracy estimate.
"""

from __future__ import annotations

from app.grn.predictor import predict_design

CASES: list[dict] = [
    {
        "id": "mesc-lif",
        "expected": "pluripotency",
        "design": {
            "cell_type": "ESC",
            "species": "mouse",
            "arms": [
                {
                    "name": "LIF",
                    "primary": True,
                    "readout_h": 72,
                    "cytokines": [
                        {"symbol": "LIF", "dose_ng_ml": 10, "start_h": 0, "duration_h": 72}
                    ],
                }
            ],
        },
    },
    {
        "id": "hipsc-maintenance",
        "expected": "pluripotency",
        "design": {
            "cell_type": "iPSC",
            "species": "human",
            "arms": [
                {
                    "name": "Maintain",
                    "primary": True,
                    "readout_h": 72,
                    "cytokines": [
                        {"symbol": "FGF2", "dose_ng_ml": 100, "start_h": 0, "duration_h": 72},
                        {"symbol": "ACTIVIN_A", "dose_ng_ml": 10, "start_h": 0, "duration_h": 72},
                    ],
                }
            ],
        },
    },
    {
        "id": "hesc-bmp4",
        "expected": "trophoblast",
        "design": {
            "cell_type": "ESC",
            "species": "human",
            "arms": [
                {
                    "name": "BMP4",
                    "primary": True,
                    "readout_h": 48,
                    "cytokines": [
                        {"symbol": "BMP4", "dose_ng_ml": 50, "start_h": 0, "duration_h": 48}
                    ],
                }
            ],
        },
    },
    {
        "id": "hesc-endoderm",
        "expected": "endoderm",
        "design": {
            "cell_type": "ESC",
            "species": "human",
            "arms": [
                {
                    "name": "DE",
                    "primary": True,
                    "readout_h": 72,
                    "cytokines": [
                        {"symbol": "ACTIVIN_A", "dose_ng_ml": 100, "start_h": 0, "duration_h": 72},
                        {"symbol": "WNT3A", "dose_ng_ml": 50, "start_h": 0, "duration_h": 72},
                    ],
                }
            ],
        },
    },
    {
        "id": "hesc-neural",
        "expected": "ectoderm",
        "design": {
            "cell_type": "ESC",
            "species": "human",
            "arms": [
                {
                    "name": "Noggin",
                    "primary": True,
                    "readout_h": 96,
                    "cytokines": [
                        {"symbol": "NOGGIN", "dose_ng_ml": 200, "start_h": 0, "duration_h": 96},
                        {"symbol": "DKK1", "dose_ng_ml": 100, "start_h": 0, "duration_h": 96},
                    ],
                }
            ],
        },
    },
    {
        "id": "mesc-mesoderm",
        "expected": "mesoderm",
        "design": {
            "cell_type": "ESC",
            "species": "mouse",
            "arms": [
                {
                    "name": "PS",
                    "primary": True,
                    "readout_h": 72,
                    "cytokines": [
                        {"symbol": "BMP4", "dose_ng_ml": 10, "start_h": 0, "duration_h": 72},
                        {"symbol": "WNT3A", "dose_ng_ml": 25, "start_h": 0, "duration_h": 72},
                    ],
                }
            ],
        },
    },
    {
        "id": "hesc-endothelial",
        "expected": "endothelial",
        "design": {
            "cell_type": "ESC",
            "species": "human",
            "arms": [
                {
                    "name": "VEGF",
                    "primary": True,
                    "readout_h": 96,
                    "cytokines": [
                        {"symbol": "VEGFA", "dose_ng_ml": 50, "start_h": 0, "duration_h": 96}
                    ],
                }
            ],
        },
    },
    {
        "id": "hesc-blood",
        "expected": "hematopoietic",
        "design": {
            "cell_type": "ESC",
            "species": "human",
            "arms": [
                {
                    "name": "HSP",
                    "primary": True,
                    "readout_h": 120,
                    "cytokines": [
                        {"symbol": "SCF", "dose_ng_ml": 100, "start_h": 0, "duration_h": 120},
                        {"symbol": "TPO", "dose_ng_ml": 50, "start_h": 0, "duration_h": 120},
                        {"symbol": "FLT3LG", "dose_ng_ml": 50, "start_h": 0, "duration_h": 120},
                    ],
                }
            ],
        },
    },
    {
        "id": "msc-osteo",
        "expected": "osteogenic",
        "design": {
            "cell_type": "MSC",
            "species": "human",
            "arms": [
                {
                    "name": "BMP2",
                    "primary": True,
                    "readout_h": 168,
                    "cytokines": [
                        {"symbol": "BMP2", "dose_ng_ml": 100, "start_h": 0, "duration_h": 168}
                    ],
                }
            ],
        },
    },
    {
        "id": "msc-chondro",
        "expected": "chondrogenic",
        "design": {
            "cell_type": "MSC",
            "species": "human",
            "arms": [
                {
                    "name": "TGFB3",
                    "primary": True,
                    "readout_h": 168,
                    "cytokines": [
                        {"symbol": "TGFB3", "dose_ng_ml": 10, "start_h": 0, "duration_h": 168}
                    ],
                }
            ],
        },
    },
    {
        "id": "msc-inflam",
        "expected": "inflammatory",
        "design": {
            "cell_type": "MSC",
            "species": "human",
            "arms": [
                {
                    "name": "License",
                    "primary": True,
                    "readout_h": 48,
                    "cytokines": [
                        {"symbol": "TNF", "dose_ng_ml": 10, "start_h": 0, "duration_h": 48},
                        {"symbol": "IFNG", "dose_ng_ml": 10, "start_h": 0, "duration_h": 48},
                    ],
                }
            ],
        },
    },
    {
        "id": "msc-expand",
        "expected": "stemness",
        "design": {
            "cell_type": "MSC",
            "species": "human",
            "arms": [
                {
                    "name": "Expand",
                    "primary": True,
                    "readout_h": 72,
                    "cytokines": [
                        {"symbol": "FGF2", "dose_ng_ml": 10, "start_h": 0, "duration_h": 72},
                        {"symbol": "PDGFB", "dose_ng_ml": 10, "start_h": 0, "duration_h": 72},
                    ],
                }
            ],
        },
    },
]


def run_benchmark() -> dict:
    rows = []
    hits = 0
    for case in CASES:
        predicted = predict_design(case["design"])
        ok = predicted["top_fate"] == case["expected"]
        hits += int(ok)
        primary = next(arm for arm in predicted["arms"] if arm["primary"])
        rows.append(
            {
                "id": case["id"],
                "expected": case["expected"],
                "predicted": predicted["top_fate"],
                "probability": primary["top_probability"],
                "match": ok,
            }
        )
    n = len(CASES)
    accuracy = hits / n if n else 0.0
    return {
        "n": n,
        "hits": hits,
        "accuracy": round(accuracy, 4),
        "acceptance_threshold": 0.70,
        "passes_acceptance": accuracy >= 0.70,
        "cases": rows,
        "interpretation_en": (
            "Acceptance test that the GRN prior recovers the canonical protocols "
            "encoded in it. This is not prospective accuracy. The ≥70% product KPI "
            "is evaluated on provenance-linked experimental outcomes."
        ),
        "interpretation_fa": (
            "آزمون پذیرش برای بازیابی پروتکل‌های شاخصی که در پیشین GRN کد شده‌اند. "
            "این عدد دقت آینده‌نگر نیست. شاخص ≥۷۰٪ محصول روی پیامدهای آزمایشی متصل‌شده "
            "در زنجیره داده سنجیده می‌شود."
        ),
    }
