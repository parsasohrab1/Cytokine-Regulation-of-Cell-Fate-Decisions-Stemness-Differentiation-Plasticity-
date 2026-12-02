import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "t.db").as_posix())
    monkeypatch.setenv("BOOTSTRAP_EXAMPLES", "0")
    monkeypatch.setenv("DEV_API_KEY", "test-key")
    monkeypatch.setenv("NEO4J_URI", "")
    monkeypatch.setenv("WEAVIATE_URL", "")
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.setenv("LLM_API_KEY", "")
    from app.main import create_app

    return TestClient(create_app())


HEADERS = {"X-API-Key": "test-key"}


def _protocol(**overrides):
    body = {
        "title": "BMP4 exit from human iPSC pluripotency",
        "cell_type": "iPSC",
        "species": "human",
        "modality": "scRNA-seq",
        "hypothesis": "A 48-hour BMP4 pulse exits human iPSC from FGF2/Activin pluripotency toward trophoblast.",
        "primary_endpoint": "Fraction of cells leaving the pluripotency neighborhood at 48 h",
        "analysis_plan": "Compare the perturbation arm with the maintenance arm using pre-specified marker sets only.",
        "control_description": "Parallel arm kept in FGF2 plus low-dose Activin A.",
        "arms": [
            {
                "name": "Maintenance",
                "primary": False,
                "readout_h": 48,
                "cytokines": [
                    {"symbol": "FGF2", "dose_ng_ml": 100, "start_h": 0, "duration_h": 48},
                    {"symbol": "ACTIVIN_A", "dose_ng_ml": 10, "start_h": 0, "duration_h": 48},
                ],
            },
            {
                "name": "BMP4 pulse",
                "primary": True,
                "readout_h": 48,
                "cytokines": [{"symbol": "BMP4", "dose_ng_ml": 50, "start_h": 0, "duration_h": 48}],
            },
        ],
        "investigator_alias": "lab.north",
        "institution": "North Bench",
        "consent": True,
    }
    body.update(overrides)
    return body


def test_predict_and_registry_round_trip(client: TestClient):
    denied = client.post("/predict", json=_protocol())
    assert denied.status_code == 401

    predicted = client.post("/predict", json=_protocol(), headers=HEADERS)
    assert predicted.status_code == 200
    body = predicted.json()
    assert body["prediction"]["top_fate"] == "trophoblast"
    assert body["fit"]["total"] >= 70

    created = client.post("/assays", json=_protocol(), headers=HEADERS)
    assert created.status_code == 201
    assay_id = created.json()["id"]
    assert assay_id.startswith("FMAP-")

    hidden = client.get(f"/assays/{assay_id}")
    assert hidden.status_code == 404

    locked = client.post(f"/assays/{assay_id}/lock", headers=HEADERS)
    assert locked.status_code == 200
    locked_body = locked.json()
    assert locked_body["status"] == "preregistered"
    digest = locked_body["versions"][0]["content_hash"]
    assert digest and len(digest) == 64
    citation = locked_body["citation"]["text"]
    assert assay_id in citation and digest in citation

    public = client.get(f"/assays/{assay_id}")
    assert public.status_code == 200
    assert public.json()["email"] is None
    assert "lab.north" == public.json()["investigator_alias"]

    amended = client.post(f"/assays/{assay_id}/amend", headers=HEADERS)
    assert amended.status_code == 200
    assert amended.json()["status"] == "amending"
    changed = _protocol(hypothesis=_protocol()["hypothesis"] + " Time zero is the medium switch.")
    updated = client.patch(f"/assays/{assay_id}", json=changed, headers=HEADERS)
    assert updated.status_code == 200
    relocked = client.post(f"/assays/{assay_id}/lock", headers=HEADERS)
    assert relocked.status_code == 200
    hashes = [item["content_hash"] for item in relocked.json()["versions"]]
    assert hashes[0] == digest
    assert hashes[1] != digest

    outcome = client.post(
        f"/assays/{assay_id}/provenance",
        headers=HEADERS,
        json={
            "version": 1,
            "arm_name": "BMP4 pulse",
            "proportions": {"trophoblast": 0.62, "pluripotency": 0.18, "other": 0.20},
            "dataset_ref": "bench-2026-014",
            "note": "Aggregate cluster shares only.",
        },
    )
    assert outcome.status_code == 201
    assert outcome.json()["result"]["top_match"] is True
    assert outcome.json()["assay"]["status"] == "executed"


def test_consent_alias_and_erasure(client: TestClient):
    refused = client.post("/assays", json=_protocol(consent=False), headers=HEADERS)
    assert refused.status_code == 422

    created = client.post("/assays", json=_protocol(), headers=HEADERS)
    assay_id = created.json()["id"]
    client.post(f"/assays/{assay_id}/lock", headers=HEADERS)
    before = client.get(f"/assays/{assay_id}").json()
    digest = before["versions"][0]["content_hash"]

    exported = client.get("/privacy/export", headers=HEADERS)
    assert exported.status_code == 200
    assert exported.json()["assays"][0]["email"] is None

    erased = client.post("/privacy/erase", json={"confirm_alias": "lab.north"}, headers=HEADERS)
    assert erased.status_code == 200
    after = client.get(f"/assays/{assay_id}").json()
    assert after["investigator_alias"] == "redacted"
    assert after["institution"] == ""
    assert after["versions"][0]["content_hash"] == digest


def test_unknown_cytokine_is_rejected(client: TestClient):
    body = _protocol()
    body["arms"][1]["cytokines"][0]["symbol"] = "NOT_A_CYTOKINE"
    response = client.post("/predict", json=body, headers=HEADERS)
    assert response.status_code == 400


def test_health_reports_local_fallbacks(client: TestClient):
    health = client.get("/health").json()
    assert health["status"] == "ok"
    assert health["services"]["neo4j"] in {"memory", "down"}
    assert health["services"]["weaviate"] in {"local", "down"}
    assert health["services"]["llm"] == "template"
