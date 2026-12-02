from app.grn.benchmark import run_benchmark
from app.grn.catalog import TEMPLATES
from app.services.fit import concordance, score_fit
from app.services.registry import scientific_payload
from app.grn.predictor import predict_design


def test_acceptance_clears_seventy_percent():
    report = run_benchmark()
    assert report["passes_acceptance"] is True
    assert report["accuracy"] >= 0.70


def test_canonical_protocols_keep_their_fates():
    report = run_benchmark()
    missed = [row["id"] for row in report["cases"] if not row["match"]]
    assert missed == []


def test_complete_two_arm_design_is_si2_ready():
    template = next(item for item in TEMPLATES if item["id"] == "hipsc-bmp4")
    payload = scientific_payload(
        {
            "title": template["title_en"],
            "cell_type": template["cell_type"],
            "species": template["species"],
            "modality": template["modality"],
            "hypothesis": template["hypothesis_en"],
            "primary_endpoint": template["endpoint_en"],
            "analysis_plan": template["analysis_en"],
            "control_description": template["control_en"],
            "arms": template["arms"],
        }
    )
    prediction = predict_design(payload)
    fit = score_fit(payload, prediction)
    assert fit["total"] >= 70
    assert fit["band"] == "si2-ready"
    assert prediction["top_fate"] == "trophoblast"


def test_underspecified_design_is_not_si2_ready():
    payload = scientific_payload(
        {
            "cell_type": "MSC",
            "species": "human",
            "arms": [
                {
                    "name": "Only",
                    "primary": True,
                    "readout_h": 168,
                    "cytokines": [
                        {"symbol": "BMP2", "dose_ng_ml": 100, "start_h": 0, "duration_h": 168}
                    ],
                }
            ],
        }
    )
    prediction = predict_design(payload)
    fit = score_fit(payload, prediction)
    assert fit["total"] < 70
    assert fit["gaps"]


def test_concordance_rewards_the_matching_fate():
    prediction = predict_design(
        {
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
        }
    )
    primary = prediction["arms"][0]
    good = concordance(primary["fates"], {"osteogenic": 0.7, "stemness": 0.2, "other": 0.1})
    bad = concordance(primary["fates"], {"inflammatory": 0.8, "stemness": 0.2})
    assert good["top_match"] is True
    assert good["concordance"] > bad["concordance"]
