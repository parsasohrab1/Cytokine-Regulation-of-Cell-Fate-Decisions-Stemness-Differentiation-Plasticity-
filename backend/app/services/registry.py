"""Assay pre-registration, versioning, provenance, and erasure."""

from __future__ import annotations

import copy
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.grn.catalog import CYTOKINE_BY_SYMBOL, TEMPLATES
from app.grn.narrative import narrate
from app.grn.predictor import predict_design
from app.models import (
    ApiKey,
    Assay,
    AssayVector,
    AssayVersion,
    AuditLog,
    ProvenanceLink,
    YearCounter,
    utcnow,
)
from app.services.fit import concordance, score_fit
from app.services.infra import content_hash, cosine, embed


class RegistryError(Exception):
    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail
        super().__init__(detail)


def audit(session: Session, actor: str, action: str, entity: str, detail: dict | None = None) -> None:
    session.add(AuditLog(actor=actor, action=action, entity=entity, detail=detail or {}))


def hash_key(raw: str) -> str:
    import hashlib

    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ensure_dev_key(session: Session, raw: str) -> ApiKey:
    digest = hash_key(raw)
    row = session.scalar(select(ApiKey).where(ApiKey.name == "development"))
    if row is None:
        row = ApiKey(name="development", key_hash=digest)
        session.add(row)
        session.flush()
    else:
        row.key_hash = digest
    return row


def scientific_payload(data: dict) -> dict:
    arms = []
    for arm in data["arms"]:
        cytokines = [
            {
                "symbol": dose["symbol"].strip().upper(),
                "dose_ng_ml": round(float(dose["dose_ng_ml"]), 4),
                "start_h": round(float(dose.get("start_h") or 0), 4),
                "duration_h": round(float(dose["duration_h"]), 4),
            }
            for dose in arm.get("cytokines", [])
        ]
        cytokines.sort(key=lambda item: (item["symbol"], item["start_h"], item["dose_ng_ml"]))
        arms.append(
            {
                "name": (arm.get("name") or "Arm").strip() or "Arm",
                "primary": bool(arm.get("primary")),
                "readout_h": round(float(arm["readout_h"]), 4),
                "cytokines": cytokines,
            }
        )
    if arms and not any(arm["primary"] for arm in arms):
        arms[-1]["primary"] = True
    unknown = [
        dose["symbol"]
        for arm in arms
        for dose in arm["cytokines"]
        if dose["symbol"] not in CYTOKINE_BY_SYMBOL
    ]
    if unknown:
        raise RegistryError(400, f"unknown cytokine: {', '.join(sorted(set(unknown)))}")
    return {
        "title": (data.get("title") or "").strip(),
        "cell_type": data["cell_type"],
        "species": data["species"],
        "modality": data.get("modality") or "unspecified",
        "hypothesis": (data.get("hypothesis") or "").strip(),
        "primary_endpoint": (data.get("primary_endpoint") or "").strip(),
        "analysis_plan": (data.get("analysis_plan") or "").strip(),
        "control_description": (data.get("control_description") or "").strip(),
        "arms": arms,
    }


def run_model(payload: dict, settings) -> tuple[dict, dict]:
    prediction = predict_design(payload)
    narrative = narrate(prediction)
    from app.services.infra import narrate_with_llm

    prediction["narrative"] = narrate_with_llm(settings, narrative, prediction)
    fit = score_fit(payload, prediction)
    return prediction, fit


def _next_id(session: Session) -> str:
    year = datetime.now(timezone.utc).year
    counter = session.get(YearCounter, year)
    if counter is None:
        counter = YearCounter(year=year, n=0)
        session.add(counter)
        session.flush()
    counter.n += 1
    session.flush()
    return f"FMAP-{year}-{counter.n:04d}"


def _versions(session: Session, assay_id: str) -> list[AssayVersion]:
    return list(
        session.scalars(
            select(AssayVersion).where(AssayVersion.assay_id == assay_id).order_by(AssayVersion.version)
        )
    )


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def version_dict(row: AssayVersion) -> dict:
    citation = None
    if row.state == "locked" and row.content_hash and row.locked_at:
        citation = citation_for(row.assay_id, row.version, row.locked_at, row.content_hash)
    return {
        "version": row.version,
        "state": row.state,
        "payload": row.payload,
        "prediction": row.prediction,
        "fit": row.fit,
        "content_hash": row.content_hash,
        "locked_at": _iso(row.locked_at),
        "created_at": _iso(row.created_at),
        "citation": citation,
    }


def citation_for(assay_id: str, version: int, locked_at: datetime, digest: str) -> dict:
    if locked_at.tzinfo is None:
        locked_at = locked_at.replace(tzinfo=timezone.utc)
    date = locked_at.date().isoformat()
    text = (
        f"FateMap AI Assay Pre-Registration {assay_id} version {version} ({date}). "
        f"Content hash sha256:{digest}. Locked before outcome collection."
    )
    return {
        "id": assay_id,
        "version": version,
        "date": date,
        "hash": digest,
        "text": text,
    }


def assay_dict(session: Session, assay: Assay, owner: bool) -> dict:
    versions = _versions(session, assay.id)
    visible = versions if owner else [row for row in versions if row.state == "locked"]
    locked = [row for row in versions if row.state == "locked"]
    latest_locked = locked[-1] if locked else None
    provenance = list(
        session.scalars(
            select(ProvenanceLink)
            .where(ProvenanceLink.assay_id == assay.id)
            .order_by(ProvenanceLink.created_at)
        )
    )
    return {
        "id": assay.id,
        "status": assay.status,
        "example": assay.example,
        "investigator_alias": assay.investigator_alias,
        "institution": assay.institution,
        "email": assay.email if owner else None,
        "consent_at": _iso(assay.consent_at),
        "created_at": _iso(assay.created_at),
        "updated_at": _iso(assay.updated_at),
        "versions": [version_dict(row) for row in visible],
        "latest_locked_version": latest_locked.version if latest_locked else None,
        "citation": version_dict(latest_locked)["citation"] if latest_locked else None,
        "provenance": [
            {
                "id": row.id,
                "version": row.version,
                "arm_name": row.arm_name,
                "observed": row.observed,
                "dataset_ref": row.dataset_ref,
                "note": row.note,
                "result": row.result,
                "created_at": _iso(row.created_at),
            }
            for row in provenance
        ],
    }


def create_assay(session: Session, owner: ApiKey, data: dict, example: bool = False) -> Assay:
    payload = scientific_payload(data)
    assay = Assay(
        id=_next_id(session),
        owner_key_id=owner.id,
        investigator_alias=data["investigator_alias"].strip(),
        institution=(data.get("institution") or "").strip(),
        email=data.get("email"),
        consent_at=utcnow(),
        status="draft",
        example=example,
    )
    session.add(assay)
    session.flush()
    session.add(AssayVersion(assay_id=assay.id, version=1, state="draft", payload=payload))
    audit(session, owner.name, "create", assay.id, {"example": example})
    session.flush()
    return assay


def update_draft(session: Session, owner: ApiKey, assay: Assay, data: dict) -> AssayVersion:
    if assay.owner_key_id != owner.id:
        raise RegistryError(403, "only the registering key can edit this draft")
    versions = _versions(session, assay.id)
    current = versions[-1]
    if current.state != "draft":
        raise RegistryError(409, "the current version is locked; amend it to open a new draft")
    current.payload = scientific_payload(data)
    assay.updated_at = utcnow()
    if any(row.state == "locked" for row in versions[:-1]):
        assay.status = "amending"
    audit(session, owner.name, "update", assay.id, {"version": current.version})
    session.flush()
    return current


def lock_version(session: Session, owner: ApiKey, assay: Assay, settings, vectors) -> AssayVersion:
    if assay.owner_key_id != owner.id:
        raise RegistryError(403, "only the registering key can lock this assay")
    versions = _versions(session, assay.id)
    current = versions[-1]
    if current.state != "draft":
        raise RegistryError(409, "there is no open draft to lock")
    if not current.payload.get("title"):
        raise RegistryError(400, "a title is required before lock")
    if len(current.payload.get("hypothesis") or "") < 40:
        raise RegistryError(400, "the hypothesis must be at least 40 characters before lock")
    if not (current.payload.get("primary_endpoint") or "").strip():
        raise RegistryError(400, "a primary endpoint is required before lock")
    prediction, fit = run_model(current.payload, settings)
    digest = content_hash(current.payload)
    current.prediction = prediction
    current.fit = fit
    current.content_hash = digest
    current.state = "locked"
    current.locked_at = utcnow()
    vector = embed(current.payload, prediction)
    session.add(
        AssayVector(
            assay_id=assay.id,
            version=current.version,
            vector=vector,
            title=current.payload.get("title") or assay.id,
        )
    )
    vectors.upsert(assay.id, current.version, current.payload.get("title") or assay.id, vector)
    assay.status = "preregistered"
    assay.updated_at = utcnow()
    audit(session, owner.name, "lock", assay.id, {"version": current.version, "hash": digest})
    session.flush()
    return current


def amend(session: Session, owner: ApiKey, assay: Assay) -> AssayVersion:
    if assay.owner_key_id != owner.id:
        raise RegistryError(403, "only the registering key can amend this assay")
    versions = _versions(session, assay.id)
    if versions[-1].state == "draft":
        raise RegistryError(409, "a draft is already open")
    locked = [row for row in versions if row.state == "locked"]
    if not locked:
        raise RegistryError(409, "lock the first version before amending")
    nxt = AssayVersion(
        assay_id=assay.id,
        version=versions[-1].version + 1,
        state="draft",
        payload=copy.deepcopy(locked[-1].payload),
    )
    session.add(nxt)
    assay.status = "amending"
    assay.updated_at = utcnow()
    audit(session, owner.name, "amend", assay.id, {"version": nxt.version})
    session.flush()
    return nxt


def add_provenance(session: Session, owner: ApiKey, assay: Assay, data: dict) -> ProvenanceLink:
    if assay.owner_key_id != owner.id:
        raise RegistryError(403, "only the registering key can link outcomes")
    version = session.scalar(
        select(AssayVersion).where(
            AssayVersion.assay_id == assay.id,
            AssayVersion.version == data["version"],
        )
    )
    if version is None or version.state != "locked" or not version.prediction:
        raise RegistryError(409, "outcomes can only be linked to a locked version")
    arms = version.prediction["arms"]
    arm = next((item for item in arms if item["name"] == data["arm_name"]), None)
    if arm is None:
        raise RegistryError(400, "arm_name does not match this version")
    result = concordance(arm["fates"], data["proportions"])
    link = ProvenanceLink(
        assay_id=assay.id,
        version=version.version,
        arm_name=data["arm_name"],
        observed=data["proportions"],
        dataset_ref=data["dataset_ref"].strip(),
        note=(data.get("note") or "").strip(),
        result=result,
    )
    session.add(link)
    assay.status = "executed"
    assay.updated_at = utcnow()
    audit(
        session,
        owner.name,
        "provenance",
        assay.id,
        {"version": version.version, "concordance": result["concordance"]},
    )
    session.flush()
    return link


def similar_local(session: Session, vector: list[float], limit: int = 5, exclude: str | None = None) -> list[dict]:
    rows = list(session.scalars(select(AssayVector)))
    latest: dict[str, AssayVector] = {}
    for row in rows:
        current = latest.get(row.assay_id)
        if current is None or row.version > current.version:
            latest[row.assay_id] = row
    ranked = []
    for row in latest.values():
        if row.assay_id == exclude:
            continue
        ranked.append(
            {
                "assay_id": row.assay_id,
                "version": row.version,
                "title": row.title,
                "score": round(cosine(vector, row.vector), 4),
            }
        )
    ranked.sort(key=lambda item: item["score"], reverse=True)
    return ranked[:limit]


def prospective_kpi(session: Session) -> dict:
    links = list(session.scalars(select(ProvenanceLink)))
    scores = []
    for link in links:
        assay = session.get(Assay, link.assay_id)
        if assay is None or assay.example:
            continue
        if link.result and "concordance" in link.result:
            scores.append(float(link.result["concordance"]))
    n = len(scores)
    mean = round(sum(scores) / n, 4) if n else None
    return {
        "n": n,
        "mean_concordance": mean,
        "kpi": 0.70,
        "meets_kpi": None if n < 5 else mean >= 0.70,
        "note_en": "Prospective KPI uses provenance linked to non-example assays. Five linked outcomes are required before a pass/fail is reported.",
        "note_fa": "شاخص آینده‌نگر فقط زنجیره داده‌های غیرنمونه را می‌شمارد. تا پنج پیامد متصل نشود، قبولی یا رد اعلام نمی‌شود.",
    }


def erase_alias(session: Session, owner: ApiKey, alias: str) -> int:
    rows = list(
        session.scalars(
            select(Assay).where(Assay.owner_key_id == owner.id, Assay.investigator_alias == alias.strip())
        )
    )
    if not rows:
        raise RegistryError(404, "no assays stored under that alias for this key")
    for row in rows:
        row.investigator_alias = "redacted"
        row.institution = ""
        row.email = None
        row.updated_at = utcnow()
    audit(session, owner.name, "erase", alias, {"assays": [row.id for row in rows]})
    session.flush()
    return len(rows)


def export_owner(session: Session, owner: ApiKey) -> dict:
    assays = list(session.scalars(select(Assay).where(Assay.owner_key_id == owner.id)))
    audit(session, owner.name, "export", owner.name, {"n": len(assays)})
    return {
        "key_name": owner.name,
        "exported_at": _iso(utcnow()),
        "assays": [assay_dict(session, assay, owner=True) for assay in assays],
    }


def template_record(template: dict) -> dict:
    return {
        "title": template["title_en"],
        "cell_type": template["cell_type"],
        "species": template["species"],
        "modality": template["modality"],
        "hypothesis": template["hypothesis_en"],
        "primary_endpoint": template["endpoint_en"],
        "analysis_plan": template["analysis_en"],
        "control_description": template["control_en"],
        "arms": template["arms"],
        "investigator_alias": "demo.lab",
        "institution": "FateMap example bench",
        "email": None,
        "consent": True,
    }


def bootstrap_examples(session: Session, owner: ApiKey, settings, vectors) -> None:
    existing = session.scalar(select(Assay.id).limit(1))
    if existing:
        return
    for template_id in ("hipsc-bmp4", "msc-osteo"):
        template = next(item for item in TEMPLATES if item["id"] == template_id)
        assay = create_assay(session, owner, template_record(template), example=True)
        lock_version(session, owner, assay, settings, vectors)
