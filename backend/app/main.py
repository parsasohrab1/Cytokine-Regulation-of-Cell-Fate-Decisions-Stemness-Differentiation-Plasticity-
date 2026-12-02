"""FateMap AI HTTP API."""

from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import load_settings
from app.db import init_db, normalize_database_url
from app.grn.benchmark import run_benchmark
from app.grn.catalog import CYTOKINES, TEMPLATES
from app.models import ApiKey, Assay, AssayVersion
from app.schemas import AssayCreate, AssayUpdate, EraseIn, ProvenanceIn, ProtocolIn
from app.services.infra import Cache, GraphStore, VectorStore, content_hash, embed
from app.services.registry import (
    RegistryError,
    add_provenance,
    amend,
    assay_dict,
    bootstrap_examples,
    create_assay,
    ensure_dev_key,
    erase_alias,
    export_owner,
    hash_key,
    lock_version,
    prospective_kpi,
    run_model,
    scientific_payload,
    similar_local,
    update_draft,
    version_dict,
)

log = logging.getLogger("fatemap")


def get_session(request: Request):
    session = request.app.state.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def require_key(
    session: Session = Depends(get_session),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> ApiKey:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="X-API-Key header is required")
    row = session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(x_api_key)))
    if row is None:
        raise HTTPException(status_code=401, detail="unknown API key")
    return row


def optional_key(
    session: Session = Depends(get_session),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> ApiKey | None:
    if not x_api_key:
        return None
    return session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(x_api_key)))


def _fail(error: RegistryError) -> None:
    raise HTTPException(status_code=error.status, detail=error.detail)


def _owned(session: Session, assay_id: str) -> Assay:
    assay = session.get(Assay, assay_id)
    if assay is None:
        raise HTTPException(status_code=404, detail="assay not found")
    return assay


def create_app() -> FastAPI:
    settings = load_settings()
    engine, session_factory = init_db(normalize_database_url(settings.database_url))
    cache = Cache(settings.redis_url)
    vectors = VectorStore(settings.weaviate_url)
    graph = GraphStore(settings)

    app = FastAPI(
        title="FateMap AI",
        version="1.0.0",
        summary="Pre-register cytokine perturbation assays and screen cell fate in silico.",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.cache = cache
    app.state.vectors = vectors
    app.state.graph = graph
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[item.strip() for item in settings.cors_origins.split(",") if item.strip()],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "model": "fatemap-grn-1.0.0",
            "services": {
                "database": "up",
                "redis": cache.backend,
                "neo4j": graph.backend,
                "weaviate": vectors.backend,
                "llm": "configured" if settings.llm_api_key else "template",
            },
        }

    @app.get("/catalog")
    def catalog():
        return {
            "cytokines": CYTOKINES,
            "cell_types": ["ESC", "iPSC", "MSC"],
            "species": ["human", "mouse"],
            "modalities": ["scRNA-seq", "bulk RNA-seq", "flow", "unspecified"],
            "templates": [
                {
                    "id": item["id"],
                    "name_en": item["name_en"],
                    "name_fa": item["name_fa"],
                    "cell_type": item["cell_type"],
                    "species": item["species"],
                    "modality": item["modality"],
                    "title_en": item["title_en"],
                    "title_fa": item["title_fa"],
                    "hypothesis_en": item["hypothesis_en"],
                    "hypothesis_fa": item["hypothesis_fa"],
                    "endpoint_en": item["endpoint_en"],
                    "endpoint_fa": item["endpoint_fa"],
                    "analysis_en": item["analysis_en"],
                    "analysis_fa": item["analysis_fa"],
                    "control_en": item["control_en"],
                    "control_fa": item["control_fa"],
                    "arms": item["arms"],
                }
                for item in TEMPLATES
            ],
        }

    @app.post("/predict")
    def predict(body: ProtocolIn, request: Request, _key: ApiKey = Depends(require_key)):
        try:
            payload = scientific_payload(body.model_dump())
        except RegistryError as error:
            _fail(error)
        digest = content_hash(payload)
        cached = request.app.state.cache.get_json(digest)
        if cached:
            cached["cached"] = True
            return cached
        prediction, fit = run_model(payload, request.app.state.settings)
        result = {"protocol": payload, "prediction": prediction, "fit": fit, "cached": False}
        request.app.state.cache.set_json(digest, result)
        return result

    @app.get("/benchmark")
    def benchmark():
        report = run_benchmark()
        return report

    @app.get("/kpi")
    def kpi(session: Session = Depends(get_session)):
        acceptance = run_benchmark()
        prospective = prospective_kpi(session)
        return {
            "acceptance": {
                "accuracy": acceptance["accuracy"],
                "passes": acceptance["passes_acceptance"],
                "threshold": acceptance["acceptance_threshold"],
            },
            "prospective": prospective,
        }

    @app.get("/grn/{symbol}")
    def grn(symbol: str, request: Request):
        try:
            return request.app.state.graph.neighborhood(symbol.upper())
        except KeyError:
            raise HTTPException(status_code=404, detail="unknown cytokine") from None

    @app.post("/assays", status_code=201)
    def post_assay(body: AssayCreate, session: Session = Depends(get_session), key: ApiKey = Depends(require_key)):
        try:
            assay = create_assay(session, key, body.model_dump())
        except RegistryError as error:
            _fail(error)
        return assay_dict(session, assay, owner=True)

    @app.get("/assays")
    def list_assays(session: Session = Depends(get_session), key: ApiKey | None = Depends(optional_key)):
        rows = list(session.scalars(select(Assay).order_by(Assay.created_at.desc())))
        items = []
        for assay in rows:
            owner = bool(key and assay.owner_key_id == key.id)
            versions = list(
                session.scalars(
                    select(AssayVersion)
                    .where(AssayVersion.assay_id == assay.id)
                    .order_by(AssayVersion.version)
                )
            )
            locked = [row for row in versions if row.state == "locked"]
            if not owner and not locked:
                continue
            shown = versions[-1] if owner else locked[-1]
            fit = (shown.fit or {}).get("total") if shown.fit else None
            top = None
            if shown.prediction:
                top = shown.prediction.get("top_fate")
            items.append(
                {
                    "id": assay.id,
                    "status": assay.status,
                    "example": assay.example,
                    "title": (shown.payload or {}).get("title") or "",
                    "cell_type": (shown.payload or {}).get("cell_type"),
                    "species": (shown.payload or {}).get("species"),
                    "investigator_alias": assay.investigator_alias,
                    "version": shown.version,
                    "state": shown.state,
                    "fit": fit,
                    "top_fate": top,
                    "updated_at": assay.updated_at.isoformat() if assay.updated_at else None,
                }
            )
        return {"assays": items}

    @app.get("/assays/{assay_id}")
    def get_assay(
        assay_id: str,
        session: Session = Depends(get_session),
        key: ApiKey | None = Depends(optional_key),
    ):
        assay = _owned(session, assay_id)
        owner = bool(key and assay.owner_key_id == key.id)
        if not owner:
            locked = session.scalar(
                select(AssayVersion).where(
                    AssayVersion.assay_id == assay.id,
                    AssayVersion.state == "locked",
                )
            )
            if locked is None:
                raise HTTPException(status_code=404, detail="assay not found")
        return assay_dict(session, assay, owner=owner)

    @app.patch("/assays/{assay_id}")
    def patch_assay(
        assay_id: str,
        body: AssayUpdate,
        session: Session = Depends(get_session),
        key: ApiKey = Depends(require_key),
    ):
        assay = _owned(session, assay_id)
        try:
            update_draft(session, key, assay, body.model_dump())
        except RegistryError as error:
            _fail(error)
        return assay_dict(session, assay, owner=True)

    @app.post("/assays/{assay_id}/lock")
    def post_lock(
        assay_id: str,
        request: Request,
        session: Session = Depends(get_session),
        key: ApiKey = Depends(require_key),
    ):
        assay = _owned(session, assay_id)
        try:
            lock_version(session, key, assay, request.app.state.settings, request.app.state.vectors)
        except RegistryError as error:
            _fail(error)
        return assay_dict(session, assay, owner=True)

    @app.post("/assays/{assay_id}/amend")
    def post_amend(
        assay_id: str,
        session: Session = Depends(get_session),
        key: ApiKey = Depends(require_key),
    ):
        assay = _owned(session, assay_id)
        try:
            amend(session, key, assay)
        except RegistryError as error:
            _fail(error)
        return assay_dict(session, assay, owner=True)

    @app.post("/assays/{assay_id}/provenance", status_code=201)
    def post_provenance(
        assay_id: str,
        body: ProvenanceIn,
        session: Session = Depends(get_session),
        key: ApiKey = Depends(require_key),
    ):
        assay = _owned(session, assay_id)
        try:
            link = add_provenance(session, key, assay, body.model_dump())
        except RegistryError as error:
            _fail(error)
        return {"id": link.id, "result": link.result, "assay": assay_dict(session, assay, owner=True)}

    @app.get("/assays/{assay_id}/similar")
    def assay_similar(assay_id: str, request: Request, session: Session = Depends(get_session)):
        assay = _owned(session, assay_id)
        version = session.scalar(
            select(AssayVersion)
            .where(AssayVersion.assay_id == assay.id, AssayVersion.state == "locked")
            .order_by(AssayVersion.version.desc())
        )
        if version is None or not version.prediction:
            raise HTTPException(status_code=409, detail="similarity is available after lock")
        vector = embed(version.payload, version.prediction)
        remote = request.app.state.vectors.search(vector, limit=8)
        if remote:
            hits = [hit for hit in remote if hit["assay_id"] != assay.id][:5]
            backend = "weaviate"
        else:
            hits = similar_local(session, vector, exclude=assay.id)
            backend = "local"
        return {"backend": backend, "hits": hits}

    @app.post("/similar")
    def similar(body: ProtocolIn, request: Request, session: Session = Depends(get_session), _key: ApiKey = Depends(require_key)):
        try:
            payload = scientific_payload(body.model_dump())
            prediction, _fit = run_model(payload, request.app.state.settings)
        except RegistryError as error:
            _fail(error)
        vector = embed(payload, prediction)
        remote = request.app.state.vectors.search(vector, limit=5)
        if remote:
            return {"backend": "weaviate", "hits": remote}
        return {"backend": "local", "hits": similar_local(session, vector)}

    @app.get("/privacy")
    def privacy():
        return {
            "lawful_basis_en": "Consent. The investigator chooses to store a pseudonymous assay protocol.",
            "lawful_basis_fa": "رضایت. پژوهشگر خودش پروتکل را با نام مستعار ذخیره می‌کند.",
            "minimisation_en": "Do not upload identifiable donor, patient, or raw single-cell matrices. Provenance accepts aggregate fate proportions and a dataset reference.",
            "minimisation_fa": "داده شناسایی‌پذیر اهداکننده، بیمار، یا ماتریس خام تک‌سلولی بارگذاری نکنید. زنجیره داده فقط سهم تجمعی سرنوشت‌ها و یک شناسه مجموعه داده می‌پذیرد.",
            "retention_en": "Locked scientific payloads and their hashes stay as the citable record. Erasure removes alias, institution, and email.",
            "retention_fa": "بدنه علمی قفل‌شده و هش آن به‌عنوان سابقه قابل استناد می‌ماند. حذف، نام مستعار و مؤسسه و ایمیل را پاک می‌کند.",
            "rights": ["access / export", "erasure of identity fields", "audit of create, lock, amend, export, erase"],
        }

    @app.get("/privacy/export")
    def privacy_export(session: Session = Depends(get_session), key: ApiKey = Depends(require_key)):
        return export_owner(session, key)

    @app.post("/privacy/erase")
    def privacy_erase(
        body: EraseIn,
        session: Session = Depends(get_session),
        key: ApiKey = Depends(require_key),
    ):
        try:
            n = erase_alias(session, key, body.confirm_alias)
        except RegistryError as error:
            _fail(error)
        return {"erased_assays": n, "alias": "redacted"}

    with session_factory() as session:
        owner = ensure_dev_key(session, settings.dev_api_key)
        if settings.bootstrap_examples:
            bootstrap_examples(session, owner, settings, vectors)
        session.commit()

    return app


app = create_app()
