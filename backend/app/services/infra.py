"""Optional infrastructure: Redis, Neo4j, Weaviate, and an OpenAI-compatible narrator."""

from __future__ import annotations

import hashlib
import logging
import math
import uuid

import httpx

from app.config import Settings
from app.grn.catalog import CYTOKINE_ORDER, EDGES, FATE_ORDER, PROGRAMS
from app.grn.predictor import grn_neighborhood

log = logging.getLogger("fatemap.infra")


def content_hash(payload: dict) -> str:
    import json

    body = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def embed(payload: dict, prediction: dict) -> list[float]:
    primary_arm = next(arm for arm in payload["arms"] if arm["primary"])
    predicted = next(arm for arm in prediction["arms"] if arm["primary"])
    probs = {row["id"]: row["probability"] for row in predicted["fates"]}
    vector: list[float] = []
    for cell in ("ESC", "iPSC", "MSC"):
        vector.append(1.0 if payload["cell_type"] == cell else 0.0)
    vector.append(1.0 if payload["species"] == "human" else 0.0)
    vector.append(1.0 if payload["species"] == "mouse" else 0.0)
    doses: dict[str, float] = {}
    for dose in primary_arm["cytokines"]:
        doses[dose["symbol"]] = doses.get(dose["symbol"], 0.0) + float(dose["dose_ng_ml"])
    scale = math.log1p(200.0)
    for symbol in CYTOKINE_ORDER:
        vector.append(math.log1p(doses.get(symbol, 0.0)) / scale)
    vector.append(min(float(primary_arm["readout_h"]) / 336.0, 1.5))
    for fate in FATE_ORDER:
        vector.append(float(probs.get(fate, 0.0)))
    return [round(value, 6) for value in vector]


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class Cache:
    def __init__(self, url: str | None):
        self.url = url
        self.backend = "disabled"
        self._client = None
        if not url:
            return
        try:
            import redis

            client = redis.Redis.from_url(url, socket_connect_timeout=0.6, socket_timeout=0.6)
            client.ping()
            self._client = client
            self.backend = "redis"
        except Exception as exc:  # noqa: BLE001
            log.info("redis unavailable: %s", exc)
            self.backend = "down"

    def get_json(self, key: str):
        if self._client is None:
            return None
        import json

        raw = self._client.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    def set_json(self, key: str, value, ttl: int = 3600) -> None:
        if self._client is None:
            return
        import json

        self._client.setex(key, ttl, json.dumps(value))


class GraphStore:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.backend = "memory"
        self._driver = None
        if not settings.neo4j_uri:
            return
        try:
            from neo4j import GraphDatabase

            driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
                connection_timeout=2,
            )
            driver.verify_connectivity()
            self._driver = driver
            self.backend = "neo4j"
            self.seed()
        except Exception as exc:  # noqa: BLE001
            log.info("neo4j unavailable: %s", exc)
            self.backend = "down"

    def seed(self) -> None:
        if self._driver is None:
            return
        with self._driver.session() as session:
            for edge in EDGES:
                session.run(
                    """
                    MERGE (c:Cytokine {symbol: $cytokine})
                    MERGE (t:TF {symbol: $tf})
                    MERGE (c)-[r:REGULATES {cells: $cells, species: $species}]->(t)
                    SET r.sign = $sign, r.weight = $weight, r.ec50 = $ec50, r.peak_h = $peak
                    """,
                    cytokine=edge[0],
                    tf=edge[1],
                    sign=edge[2],
                    weight=edge[3],
                    ec50=edge[4],
                    peak=edge[6],
                    cells=edge[8],
                    species=edge[9],
                )
            for fate, genes in PROGRAMS.items():
                for gene in genes:
                    session.run(
                        """
                        MERGE (t:TF {symbol: $tf})
                        MERGE (f:Fate {name: $fate})
                        MERGE (t)-[:MEMBER_OF]->(f)
                        """,
                        tf=gene,
                        fate=fate,
                    )

    def neighborhood(self, symbol: str) -> dict:
        local = grn_neighborhood(symbol)
        local["backend"] = "memory"
        if self._driver is None:
            return local
        try:
            with self._driver.session() as session:
                rows = session.run(
                    """
                    MATCH (c:Cytokine {symbol: $symbol})-[r:REGULATES]->(t:TF)
                    OPTIONAL MATCH (t)-[:MEMBER_OF]->(f:Fate)
                    RETURN t.symbol AS tf, r.sign AS sign, r.weight AS weight, collect(DISTINCT f.name) AS fates
                    """,
                    symbol=symbol,
                ).data()
            if not rows:
                return local
            regulations = []
            links = []
            for row in rows:
                fates = [name for name in row["fates"] if name]
                regulations.append(
                    {
                        "symbol": row["tf"],
                        "sign": int(row["sign"]),
                        "weight": float(row["weight"]),
                        "fates": fates,
                    }
                )
                for fate in fates:
                    links.append({"tf": row["tf"], "fate": fate})
            local["regulations"] = regulations
            local["fate_links"] = links
            local["backend"] = "neo4j"
            return local
        except Exception as exc:  # noqa: BLE001
            log.info("neo4j read failed: %s", exc)
            return local


class VectorStore:
    def __init__(self, url: str | None):
        self.url = url.rstrip("/") if url else None
        self.backend = "local"
        if not self.url:
            return
        try:
            self.ensure_schema()
            self.backend = "weaviate"
        except Exception as exc:  # noqa: BLE001
            log.info("weaviate unavailable: %s", exc)
            self.backend = "down"

    def ensure_schema(self) -> None:
        schema = {
            "class": "FateAssay",
            "vectorizer": "none",
            "vectorIndexConfig": {"distance": "cosine"},
            "properties": [
                {"name": "assayId", "dataType": ["text"]},
                {"name": "title", "dataType": ["text"]},
                {"name": "version", "dataType": ["int"]},
            ],
        }
        with httpx.Client(timeout=2.0) as client:
            found = client.get(f"{self.url}/v1/schema/FateAssay")
            if found.status_code == 404:
                created = client.post(f"{self.url}/v1/schema", json=schema)
                created.raise_for_status()

    def upsert(self, assay_id: str, version: int, title: str, vector: list[float]) -> bool:
        if self.backend != "weaviate" or self.url is None:
            return False
        object_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"fatemap:{assay_id}:{version}"))
        body = {
            "class": "FateAssay",
            "id": object_id,
            "properties": {"assayId": assay_id, "title": title, "version": version},
            "vector": vector,
        }
        try:
            with httpx.Client(timeout=2.5) as client:
                response = client.put(f"{self.url}/v1/objects/{object_id}", json=body)
                if response.status_code not in {200, 201, 204}:
                    response = client.post(f"{self.url}/v1/objects", json=body)
                response.raise_for_status()
            return True
        except Exception as exc:  # noqa: BLE001
            log.info("weaviate upsert failed: %s", exc)
            return False

    def search(self, vector: list[float], limit: int = 5) -> list[dict] | None:
        if self.backend != "weaviate" or self.url is None:
            return None
        query = {
            "query": """
            {
              Get {
                FateAssay(nearVector: {vector: %s}, limit: %d) {
                  assayId
                  title
                  version
                  _additional { distance }
                }
              }
            }
            """
            % (vector, limit)
        }
        try:
            with httpx.Client(timeout=2.5) as client:
                response = client.post(f"{self.url}/v1/graphql", json=query)
                response.raise_for_status()
                rows = response.json()["data"]["Get"]["FateAssay"] or []
            hits = []
            for row in rows:
                distance = float(row.get("_additional", {}).get("distance") or 0)
                hits.append(
                    {
                        "assay_id": row["assayId"],
                        "version": row["version"],
                        "title": row["title"],
                        "score": round(max(0.0, 1.0 - distance), 4),
                    }
                )
            return hits
        except Exception as exc:  # noqa: BLE001
            log.info("weaviate search failed: %s", exc)
            return None


def narrate_with_llm(settings: Settings, template: dict, prediction: dict) -> dict:
    if not settings.llm_api_key:
        return template
    base = (settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
    primary = next(arm for arm in prediction["arms"] if arm["primary"])
    prompt = (
        "Rewrite the assay interpretation in English and Persian. "
        "Use only the numbers and fate names in the template. Do not add biological claims. "
        "Return JSON with keys en and fa.\n\n"
        f"Template EN: {template['en']}\nTemplate FA: {template['fa']}\n"
        f"Top fate: {primary['top_fate']} probability: {primary['top_probability']}"
    )
    try:
        with httpx.Client(timeout=20) as client:
            response = client.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json={
                    "model": settings.llm_model,
                    "temperature": 0.2,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You paraphrase computational screening results. You never invent measurements.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
        import json

        start = text.find("{")
        end = text.rfind("}")
        parsed = json.loads(text[start : end + 1])
        if not parsed.get("en") or not parsed.get("fa"):
            return template
        return {"en": parsed["en"], "fa": parsed["fa"], "source": "llm"}
    except Exception as exc:  # noqa: BLE001
        log.info("llm narrative skipped: %s", exc)
        return template
