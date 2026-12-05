# SPDX-License-Identifier: Apache-2.0
"""Hybrid dense + BM25 + graph KnowledgeStore with SQLite local and ArangoDB 3.11 OPEA adapters."""
from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import httpx

from genie_overlay.label_contract import decode_search_start
from genie_overlay.protocol import IngestionLogEntry, RetrievedChunk

_TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-žА-яЁёЇїІіЄєҐґЃѓЌќЅѕЉљЊњЏџ]+")
_EMBED_DIM = 256


class TEIEmbeddingClient:
    """HTTP client for HuggingFace Text Embeddings Inference (/embed, MIT BAAI/bge-large-en-v1.5)."""

    def __init__(
        self,
        endpoint: str | None = None,
        *,
        http_client: httpx.Client | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.endpoint = (endpoint if endpoint is not None else os.getenv("TEI_EMBEDDING_ENDPOINT", "")).rstrip("/")
        self._client = http_client
        self.timeout = timeout

    @property
    def enabled(self) -> bool:
        return bool(self.endpoint)

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.endpoint:
            return [local_embed(t) for t in texts]
        payload = {"inputs": texts, "normalize": True, "truncate": True}
        if self._client is not None:
            resp = self._client.post(f"{self.endpoint}/embed", json=payload, timeout=self.timeout)
        else:
            resp = httpx.post(f"{self.endpoint}/embed", json=payload, timeout=self.timeout)
        resp.raise_for_status()
        vectors = resp.json()
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise RuntimeError(f"TEI /embed returned unexpected payload shape for {len(texts)} inputs")
        return [[float(v) for v in row] for row in vectors]

    def embed_one(self, text: str) -> list[float]:
        return self.embed_batch([text])[0]


@runtime_checkable
class KnowledgeStore(Protocol):
    backend_name: str
    embedding_backend: str

    def health_check(self) -> dict[str, Any]: ...
    def close(self) -> None: ...
    def ingest_chunks(
        self,
        *,
        document_id: str,
        document_name: str,
        url: str,
        graph_name: str,
        language: str,
        category_labels: list[str],
        service_labels: list[str],
        units: list[tuple[str, str, str, dict[str, Any]]],
        entities: list[str] | None = None,
    ) -> IngestionLogEntry: ...
    def retract_document(self, document_id: str) -> IngestionLogEntry: ...
    def list_documents(self, graph_name: str | None = None) -> list[dict[str, Any]]: ...
    def get_document_chunks(self, document_id: str) -> list[dict[str, Any]]: ...
    def hybrid_search(
        self,
        query: str,
        *,
        k: int = 10,
        fetch_k: int = 20,
        search_start: str = "chunk",
        graph_name: str = "GRAPH",
        dense_weight: float = 0.6,
        lexical_weight: float = 0.4,
        rrf_k: int = 60,
        score_threshold: float = 0.0,
        enable_traversal: bool = False,
        traversal_max_returned: int = 5,
    ) -> list[RetrievedChunk]: ...


def tokenize(text: str) -> list[str]:
    return [tok.lower() for tok in _TOKEN_RE.findall(text)]


def local_embed(text: str, dim: int = _EMBED_DIM) -> list[float]:
    """Deterministic local dense projection (feature hashing + char 3-grams) for zero-GPU mode."""
    vec = [0.0] * dim
    tokens = tokenize(text)
    if not tokens:
        return vec
    for tok in tokens:
        h = int.from_bytes(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest(), "little")
        vec[h % dim] += 1.0
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                gram = tok[i : i + 3]
                gh = int.from_bytes(hashlib.blake2b(gram.encode("utf-8"), digest_size=4).digest(), "little")
                vec[gh % dim] += 0.35
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=False))


class SQLiteHybridStore:
    """In-process hybrid vector + FTS5 BM25 + graph store honoring GENIE.AI contracts."""

    backend_name: str = "sqlite-fts5"

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        filter_strategy: str = "OR",
        tei_client: TEIEmbeddingClient | None = None,
    ) -> None:
        self.db_path = str(db_path)
        self.filter_strategy = filter_strategy.upper()
        self.tei_client = tei_client or TEIEmbeddingClient()
        # SQLiteHybridStore always uses deterministic local feature-hash embeddings.
        self.embedding_backend = "local-hash-256d"
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def health_check(self) -> dict[str, Any]:
        return {
            "ok": True,
            "store_backend": self.backend_name,
            "embedding_backend": self.embedding_backend,
        }

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                document_name TEXT NOT NULL,
                url TEXT NOT NULL,
                graph_name TEXT NOT NULL,
                text TEXT NOT NULL,
                original_text TEXT NOT NULL,
                original_language TEXT NOT NULL,
                locator TEXT NOT NULL,
                category_labels TEXT NOT NULL,
                service_labels TEXT NOT NULL,
                embedding TEXT NOT NULL,
                metadata TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                chunk_id UNINDEXED,
                text,
                original_text,
                document_name
            );
            CREATE TABLE IF NOT EXISTS graph_edges (
                source_chunk_id TEXT NOT NULL,
                entity TEXT NOT NULL,
                graph_name TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_graph_edges_entity ON graph_edges(entity);
            CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(document_id);
            CREATE TABLE IF NOT EXISTS ingestion_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                action TEXT NOT NULL,
                file_id TEXT NOT NULL,
                document_name TEXT NOT NULL,
                graph_name TEXT NOT NULL,
                chunk_count INTEGER NOT NULL,
                language TEXT NOT NULL,
                status TEXT NOT NULL,
                detail TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def ingest_chunks(
        self,
        *,
        document_id: str,
        document_name: str,
        url: str,
        graph_name: str,
        language: str,
        category_labels: list[str],
        service_labels: list[str],
        units: list[tuple[str, str, str, dict[str, Any]]],
        entities: list[str] | None = None,
    ) -> IngestionLogEntry:
        """Ingest units as `(locator, english_text, original_text, metadata)`."""
        # Idempotent re-ingest replaces any existing version of document_id.
        self.retract_document(document_id, record_log=False)

        now = datetime.now(UTC).isoformat()
        cur = self._conn.cursor()
        for idx, (locator, en_text, orig_text, meta) in enumerate(units, start=1):
            chunk_id = f"{document_id}::c{idx}"
            emb = local_embed(en_text)
            cur.execute(
                """
                INSERT INTO chunks (
                    chunk_id, document_id, document_name, url, graph_name,
                    text, original_text, original_language, locator,
                    category_labels, service_labels, embedding, metadata, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk_id,
                    document_id,
                    document_name,
                    url,
                    graph_name,
                    en_text,
                    orig_text,
                    language,
                    locator,
                    json.dumps(category_labels),
                    json.dumps(service_labels),
                    json.dumps(emb),
                    json.dumps(meta, ensure_ascii=False),
                    now,
                ),
            )
            cur.execute(
                "INSERT INTO chunks_fts (chunk_id, text, original_text, document_name) VALUES (?, ?, ?, ?)",
                (chunk_id, en_text, orig_text, document_name),
            )
            for entity in entities or []:
                norm = entity.strip().lower()
                if norm:
                    cur.execute(
                        "INSERT INTO graph_edges (source_chunk_id, entity, graph_name) VALUES (?, ?, ?)",
                        (chunk_id, norm, graph_name),
                    )

        entry = IngestionLogEntry(
            timestamp=now,
            action="ingest",
            file_id=document_id,
            document_name=document_name,
            graph_name=graph_name,
            chunk_count=len(units),
            language=language,
            status="ok",
            detail=f"ingested {len(units)} chunks",
        )
        cur.execute(
            """
            INSERT INTO ingestion_log
                (timestamp, action, file_id, document_name, graph_name, chunk_count, language, status, detail)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry.timestamp,
                entry.action,
                entry.file_id,
                entry.document_name,
                entry.graph_name,
                entry.chunk_count,
                entry.language,
                entry.status,
                entry.detail,
            ),
        )
        self._conn.commit()
        return entry

    def retract_document(self, document_id: str, *, record_log: bool = True) -> IngestionLogEntry:
        cur = self._conn.cursor()
        rows = cur.execute(
            "SELECT chunk_id, document_name, graph_name, original_language FROM chunks WHERE document_id = ?",
            (document_id,),
        ).fetchall()
        chunk_ids = [r["chunk_id"] for r in rows]
        doc_name = rows[0]["document_name"] if rows else document_id
        graph_name = rows[0]["graph_name"] if rows else "GRAPH"
        lang = rows[0]["original_language"] if rows else "en"

        if chunk_ids:
            placeholders = ",".join("?" for _ in chunk_ids)
            cur.execute(f"DELETE FROM chunks_fts WHERE chunk_id IN ({placeholders})", chunk_ids)
            cur.execute(f"DELETE FROM graph_edges WHERE source_chunk_id IN ({placeholders})", chunk_ids)
            cur.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))

        now = datetime.now(UTC).isoformat()
        entry = IngestionLogEntry(
            timestamp=now,
            action="retract",
            file_id=document_id,
            document_name=doc_name,
            graph_name=graph_name,
            chunk_count=len(chunk_ids),
            language=lang,
            status="ok",
            detail=f"retracted {len(chunk_ids)} chunks",
        )
        if record_log:
            cur.execute(
                """
                INSERT INTO ingestion_log
                    (timestamp, action, file_id, document_name, graph_name, chunk_count, language, status, detail)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.timestamp,
                    entry.action,
                    entry.file_id,
                    entry.document_name,
                    entry.graph_name,
                    entry.chunk_count,
                    entry.language,
                    entry.status,
                    entry.detail,
                ),
            )
        self._conn.commit()
        return entry

    def list_documents(self) -> list[dict[str, Any]]:
        cur = self._conn.cursor()
        rows = cur.execute(
            """
            SELECT document_id, document_name, url, graph_name, original_language,
                   category_labels, service_labels, COUNT(*) AS chunk_count, MIN(created_at) AS created_at
            FROM chunks
            GROUP BY document_id
            ORDER BY document_id
            """
        ).fetchall()
        return [
            {
                "document_id": r["document_id"],
                "document_name": r["document_name"],
                "url": r["url"],
                "graph_name": r["graph_name"],
                "language": r["original_language"],
                "categoryLabels": json.loads(r["category_labels"]),
                "serviceLabels": json.loads(r["service_labels"]),
                "chunk_count": r["chunk_count"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def get_document_chunks(self, document_id: str) -> list[dict[str, Any]]:
        cur = self._conn.cursor()
        rows = cur.execute(
            """
            SELECT chunk_id, document_id, document_name, url, graph_name, text,
                   original_text, original_language, locator, category_labels, service_labels, metadata
            FROM chunks
            WHERE document_id = ?
            ORDER BY chunk_id
            """,
            (document_id,),
        ).fetchall()
        return [
            {
                "chunk_id": r["chunk_id"],
                "document_id": r["document_id"],
                "document_name": r["document_name"],
                "url": r["url"],
                "graph_name": r["graph_name"],
                "text": r["text"],
                "original_text": r["original_text"],
                "original_language": r["original_language"],
                "locator": r["locator"],
                "categoryLabels": json.loads(r["category_labels"]),
                "serviceLabels": json.loads(r["service_labels"]),
                "metadata": json.loads(r["metadata"]),
            }
            for r in rows
        ]

    def _matches_labels(self, chunk_labels: set[str], required_labels: list[str]) -> bool:
        if not required_labels:
            return True
        lowered = {lbl.lower() for lbl in chunk_labels}
        req = [lbl.lower() for lbl in required_labels]
        if self.filter_strategy == "AND":
            return all(r in lowered for r in req)
        return any(r in lowered for r in req)

    def hybrid_search(
        self,
        query: str,
        *,
        search_start: str = "chunk",
        k: int = 10,
        dense_weight: float = 0.6,
        lexical_weight: float = 0.4,
        rrf_k: int = 60,
        score_threshold: float = 0.0,
        enable_traversal: bool = False,
        traversal_max_returned: int = 3,
    ) -> list[RetrievedChunk]:
        decoded = decode_search_start(search_start)
        allowed_graphs = set(decoded.graphs)
        sticky_graphs = (set(decoded.sticky) & allowed_graphs) if allowed_graphs else set(decoded.sticky)
        if decoded.no_legacy:
            sticky_graphs.discard("GRAPH")

        cur = self._conn.cursor()
        all_rows = cur.execute("SELECT * FROM chunks").fetchall()

        filtered_rows = []
        for r in all_rows:
            gname = r["graph_name"]
            if decoded.no_legacy and gname == "GRAPH":
                continue
            if allowed_graphs and gname not in allowed_graphs:
                continue
            cat_labels = json.loads(r["category_labels"])
            svc_labels = json.loads(r["service_labels"])
            if not self._matches_labels(set(cat_labels) | set(svc_labels), decoded.labels):
                continue
            filtered_rows.append(r)

        if not filtered_rows:
            return []

        query_emb = local_embed(query)
        q_tokens = tokenize(query)

        # Lexical leg via FTS5 BM25
        bm25_scores: dict[str, float] = {}
        if q_tokens:
            fts_query = " OR ".join(f'"{t}"' for t in dict.fromkeys(q_tokens[:16]))
            try:
                fts_rows = cur.execute(
                    "SELECT chunk_id, bm25(chunks_fts) AS rank FROM chunks_fts WHERE chunks_fts MATCH ? LIMIT 200",
                    (fts_query,),
                ).fetchall()
                for fr in fts_rows:
                    # FTS5 bm25() returns negative scores (more negative = better).
                    bm25_scores[fr["chunk_id"]] = max(0.0, -float(fr["rank"]))
            except sqlite3.OperationalError:
                pass

        # Dense leg
        dense_scores: dict[str, float] = {}
        for r in filtered_rows:
            emb = json.loads(r["embedding"])
            dense_scores[r["chunk_id"]] = max(0.0, cosine_similarity(query_emb, emb))

        dense_ranked = sorted(filtered_rows, key=lambda r: dense_scores[r["chunk_id"]], reverse=True)
        lex_ranked = sorted(filtered_rows, key=lambda r: bm25_scores.get(r["chunk_id"], 0.0), reverse=True)

        dense_rank_pos = {r["chunk_id"]: idx + 1 for idx, r in enumerate(dense_ranked)}
        lex_rank_pos = {
            r["chunk_id"]: idx + 1 for idx, r in enumerate(lex_ranked) if bm25_scores.get(r["chunk_id"], 0.0) > 0
        }

        max_rrf = (dense_weight / (rrf_k + 1)) + (lexical_weight / (rrf_k + 1))
        scored: list[RetrievedChunk] = []
        row_by_id = {r["chunk_id"]: r for r in filtered_rows}

        for r in filtered_rows:
            cid = r["chunk_id"]
            d_score = dense_scores[cid]
            l_score = bm25_scores.get(cid, 0.0)
            if l_score <= 0.0 and d_score < 0.14:
                continue
            rrf = dense_weight / (rrf_k + dense_rank_pos[cid])
            if cid in lex_rank_pos:
                rrf += lexical_weight / (rrf_k + lex_rank_pos[cid])
            lexical_norm = min(1.0, l_score / 8.0) if l_score > 0 else 0.0
            signal_strength = min(1.0, max(d_score * 1.4, lexical_norm))
            combined = (0.45 * (rrf / max_rrf) + 0.35 * d_score + 0.20 * lexical_norm) * (0.35 + 0.65 * signal_strength)
            if sticky_graphs and r["graph_name"] in sticky_graphs:
                combined = min(1.0, combined + 0.05)
            if combined < score_threshold:
                continue
            scored.append(
                RetrievedChunk(
                    chunk_id=cid,
                    document_id=r["document_id"],
                    document_name=r["document_name"],
                    url=r["url"],
                    text=r["text"],
                    original_text=r["original_text"],
                    original_language=r["original_language"],
                    locator=r["locator"],
                    graph_name=r["graph_name"],
                    categoryLabels=json.loads(r["category_labels"]),
                    serviceLabels=json.loads(r["service_labels"]),
                    dense_score=round(d_score, 4),
                    lexical_score=round(l_score, 4),
                    score=round(min(1.0, combined), 4),
                    metadata=json.loads(r["metadata"]),
                )
            )

        scored.sort(key=lambda item: item.score, reverse=True)
        top = scored[:k]

        if enable_traversal and top:
            top_ids = {c.chunk_id for c in top}
            placeholders = ",".join("?" for _ in top_ids)
            ent_rows = cur.execute(
                f"SELECT DISTINCT entity FROM graph_edges WHERE source_chunk_id IN ({placeholders})",
                list(top_ids),
            ).fetchall()
            entities = [er["entity"] for er in ent_rows]
            if entities:
                e_ph = ",".join("?" for _ in entities)
                neighbor_rows = cur.execute(
                    f"SELECT DISTINCT source_chunk_id FROM graph_edges WHERE entity IN ({e_ph})",
                    entities,
                ).fetchall()
                added = 0
                for nr in neighbor_rows:
                    nid = nr["source_chunk_id"]
                    if nid in top_ids or nid not in row_by_id:
                        continue
                    r = row_by_id[nid]
                    top.append(
                        RetrievedChunk(
                            chunk_id=nid,
                            document_id=r["document_id"],
                            document_name=r["document_name"],
                            url=r["url"],
                            text=r["text"],
                            original_text=r["original_text"],
                            original_language=r["original_language"],
                            locator=r["locator"],
                            graph_name=r["graph_name"],
                            categoryLabels=json.loads(r["category_labels"]),
                            serviceLabels=json.loads(r["service_labels"]),
                            dense_score=round(dense_scores.get(nid, 0.0), 4),
                            lexical_score=round(bm25_scores.get(nid, 0.0), 4),
                            score=round(max(0.25, dense_scores.get(nid, 0.0)), 4),
                            metadata={**json.loads(r["metadata"]), "graph_traversed": True},
                        )
                    )
                    top_ids.add(nid)
                    added += 1
                    if added >= traversal_max_returned:
                        break

        return top


class ArangoHybridStore:
    """Production GENIE.AI ArangoDB 3.11 (Apache-2.0) HTTP/AQL hybrid retriever & graph store.

    Implements full ingest, retract, list, source lookup, ArangoSearch BM25 (`text_en`),
    bounded cosine similarity over TEI 1024-dim embeddings (compatible with Apache-2.0 ArangoDB 3.11
    without requiring ArangoDB 3.12+ source-available vector indexes), RRF fusion, label/graph
    scoping (`search_start`), and entity graph traversal.
    """

    backend_name: str = "arangodb-3.11"

    def __init__(
        self,
        url: str | None = None,
        db_name: str | None = None,
        user: str | None = None,
        password: str | None = None,
        graph_name: str = "GRAPH",
        filter_strategy: str = "OR",
        tei_client: TEIEmbeddingClient | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.url = (url if url is not None else os.getenv("ARANGO_URL", "")).rstrip("/")
        if not self.url:
            raise RuntimeError("ARANGO_URL is required when instantiating ArangoHybridStore in opea mode.")
        self.db_name = db_name or os.getenv("ARANGO_DB_NAME", "_system")
        self.user = user or os.getenv("ARANGO_USER", "root")
        self.password = password if password is not None else os.getenv("ARANGO_PASSWORD", "")
        self.graph_name = graph_name
        self.filter_strategy = filter_strategy.upper()
        self.tei_client = tei_client or TEIEmbeddingClient()
        self.embedding_backend = "tei-http" if self.tei_client.enabled else "local-hash-256d"
        self._client = http_client
        self._ensured_graphs: set[str] = set()
        self._known_graphs: set[str] = {graph_name}

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        full_url = f"{self.url}{path}"
        kwargs.setdefault("timeout", 15.0)
        if self._client is not None:
            return self._client.request(method, full_url, auth=(self.user, self.password), **kwargs)
        return httpx.request(method, full_url, auth=(self.user, self.password), **kwargs)

    def _aql(self, query: str, bind_vars: dict[str, Any] | None = None) -> list[Any]:
        resp = self._request(
            "POST",
            f"/_db/{self.db_name}/_api/cursor",
            json={"query": query, "bindVars": bind_vars or {}},
        )
        resp.raise_for_status()
        payload = resp.json()
        rows: list[Any] = list(payload.get("result", []))
        cursor_id = payload.get("id")
        has_more = bool(payload.get("hasMore"))
        try:
            while has_more and cursor_id:
                nxt = self._request("PUT", f"/_db/{self.db_name}/_api/cursor/{cursor_id}")
                nxt.raise_for_status()
                payload = nxt.json()
                rows.extend(payload.get("result", []))
                has_more = bool(payload.get("hasMore"))
                cursor_id = payload.get("id") or cursor_id
        except Exception:
            if cursor_id:
                with contextlib.suppress(Exception):
                    self._request("DELETE", f"/_db/{self.db_name}/_api/cursor/{cursor_id}")
            raise
        return rows

    def _discover_graphs(self, *, strict: bool = False) -> list[str]:
        discovered = set(self._known_graphs)
        try:
            resp = self._request("GET", f"/_db/{self.db_name}/_api/collection?excludeSystem=true")
            resp.raise_for_status()
            data = resp.json()
            for col in data.get("result", []) if isinstance(data, dict) else []:
                name = str(col.get("name", "")) if isinstance(col, dict) else ""
                if name.endswith("_SOURCE") and len(name) > len("_SOURCE"):
                    gname = name[: -len("_SOURCE")]
                    discovered.add(gname)
                    self._known_graphs.add(gname)
        except Exception:
            if strict:
                raise
        return sorted(discovered)

    def health_check(self) -> dict[str, Any]:
        resp = self._request("GET", "/_api/version")
        resp.raise_for_status()
        info = resp.json()
        return {
            "ok": True,
            "store_backend": self.backend_name,
            "embedding_backend": self.embedding_backend,
            "arango_version": str(info.get("version", "unknown")),
        }

    def close(self) -> None:
        if self._client is not None:
            self._client.close()

    def ensure_graph_schema(self, graph_name: str) -> None:
        safe = re.sub(r"[^A-Za-z0-9_]", "_", graph_name)
        if safe in self._ensured_graphs:
            return
        src_col = f"{safe}_SOURCE"
        edge_col = f"{safe}_EDGES"
        view_name = f"{safe}_BM25_VIEW"
        for col in (src_col, edge_col):
            r = self._request("POST", f"/_db/{self.db_name}/_api/collection", json={"name": col, "type": 2})
            if r.status_code not in (200, 201, 409):
                r.raise_for_status()
        v_resp = self._request(
            "POST",
            f"/_db/{self.db_name}/_api/view",
            json={
                "name": view_name,
                "type": "arangosearch",
                "links": {
                    src_col: {
                        "includeAllFields": False,
                        "fields": {
                            "text": {"analyzers": ["text_en"]},
                            "document_name": {"analyzers": ["text_en"]},
                            "original_text": {"analyzers": ["identity", "text_en"]},
                        },
                    }
                },
            },
        )
        if v_resp.status_code not in (200, 201, 409):
            v_resp.raise_for_status()
        self._ensured_graphs.add(safe)
        self._known_graphs.add(safe)

    def bootstrap_graphs(self, graph_names: list[str]) -> None:
        for g in graph_names or [self.graph_name]:
            if g:
                self.ensure_graph_schema(g)

    def _embed(self, text: str) -> list[float]:
        return self.tei_client.embed_one(text) if self.tei_client.enabled else local_embed(text)

    def ingest_chunks(
        self,
        *,
        document_id: str,
        document_name: str,
        url: str,
        graph_name: str,
        language: str,
        category_labels: list[str],
        service_labels: list[str],
        units: list[tuple[str, str, str, dict[str, Any]]],
        entities: list[str] | None = None,
    ) -> IngestionLogEntry:
        safe = re.sub(r"[^A-Za-z0-9_]", "_", graph_name)
        self.ensure_graph_schema(safe)
        src_col = f"{safe}_SOURCE"
        edge_col = f"{safe}_EDGES"
        self.retract_document(document_id)

        texts = [f"{document_name} {en_text}" for _, en_text, _, _ in units]
        vectors = self.tei_client.embed_batch(texts) if self.tei_client.enabled else [local_embed(t) for t in texts]
        now = datetime.now(UTC).isoformat()

        chunk_docs: list[dict[str, Any]] = []
        edge_docs: list[dict[str, Any]] = []
        for idx, ((locator, en_text, orig_text, meta), vec) in enumerate(zip(units, vectors, strict=True)):
            chunk_key = hashlib.sha256(f"{document_id}:{idx}:{locator}".encode()).hexdigest()[:24]
            chunk_docs.append(
                {
                    "_key": chunk_key,
                    "chunk_id": chunk_key,
                    "file_id": document_id,
                    "document_id": document_id,
                    "file_name": document_name,
                    "document_name": document_name,
                    "url": url,
                    "graph_name": safe,
                    "language": language,
                    "locator": locator,
                    "text": en_text,
                    "original_text": orig_text,
                    "category_labels": list(category_labels),
                    "service_labels": list(service_labels),
                    "embedding": vec,
                    "metadata": dict(meta),
                    "created_at": now,
                }
            )
            for ent in entities or []:
                edge_docs.append(
                    {
                        "source_chunk_id": chunk_key,
                        "document_id": document_id,
                        "entity": ent.lower(),
                        "graph_name": safe,
                    }
                )

        if chunk_docs:
            resp = self._request("POST", f"/_db/{self.db_name}/_api/document/{src_col}", json=chunk_docs)
            resp.raise_for_status()
        if edge_docs:
            resp = self._request("POST", f"/_db/{self.db_name}/_api/document/{edge_col}", json=edge_docs)
            resp.raise_for_status()

        return IngestionLogEntry(
            timestamp=now,
            action="ingest",
            file_id=document_id,
            document_name=document_name,
            graph_name=safe,
            chunk_count=len(chunk_docs),
            language=language,
            status="ok",
        )

    def retract_document(self, document_id: str) -> IngestionLogEntry:
        removed = 0
        for safe in self._discover_graphs(strict=True):
            src_col = f"{safe}_SOURCE"
            edge_col = f"{safe}_EDGES"
            try:
                res = self._aql(
                    f"FOR doc IN `{src_col}` FILTER doc.document_id == @doc_id REMOVE doc IN `{src_col}` RETURN OLD._key",
                    {"doc_id": document_id},
                )
                removed += len(res)
                self._aql(
                    f"FOR e IN `{edge_col}` FILTER e.document_id == @doc_id REMOVE e IN `{edge_col}`",
                    {"doc_id": document_id},
                )
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404:
                    continue
                raise
        return IngestionLogEntry(
            timestamp=datetime.now(UTC).isoformat(),
            action="retract",
            file_id=document_id,
            document_name=document_id,
            graph_name=self.graph_name,
            chunk_count=removed,
            language="en",
            status="ok",
        )

    def list_documents(self, graph_name: str | None = None) -> list[dict[str, Any]]:
        graphs = [re.sub(r"[^A-Za-z0-9_]", "_", graph_name)] if graph_name else self._discover_graphs()
        docs_by_id: dict[str, dict[str, Any]] = {}
        for safe in graphs:
            src_col = f"{safe}_SOURCE"
            try:
                rows = self._aql(
                    f"FOR doc IN `{src_col}` "
                    "COLLECT doc_id = doc.document_id INTO grp "
                    "LET first = FIRST(grp).doc "
                    "RETURN {document_id: doc_id, document_name: first.document_name, url: first.url, "
                    "graph_name: first.graph_name, language: first.language, "
                    "categoryLabels: first.category_labels, serviceLabels: first.service_labels, "
                    "chunk_count: LENGTH(grp), created_at: first.created_at}"
                )
                for row in rows:
                    docs_by_id[str(row["document_id"])] = dict(row)
            except httpx.HTTPError:
                continue
        return list(docs_by_id.values())

    def get_document_chunks(self, document_id: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for safe in self._discover_graphs():
            src_col = f"{safe}_SOURCE"
            try:
                rows = self._aql(
                    f"FOR doc IN `{src_col}` FILTER doc.document_id == @doc_id "
                    "RETURN {chunk_id: doc.chunk_id, document_id: doc.document_id, document_name: doc.document_name, "
                    "url: doc.url, graph_name: doc.graph_name, original_language: doc.language, language: doc.language, "
                    "locator: doc.locator, text: doc.text, original_text: doc.original_text, "
                    "categoryLabels: doc.category_labels, serviceLabels: doc.service_labels, metadata: doc.metadata}",
                    {"doc_id": document_id},
                )
                for r in rows:
                    row_dict = dict(r)
                    if "original_language" not in row_dict:
                        row_dict["original_language"] = str(row_dict.get("language") or "en")
                    out.append(row_dict)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404:
                    continue
                raise
        return out

    def query_bm25_view(
        self,
        query_text: str,
        k: int = 10,
        graph_name: str | None = None,
        req_labels: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        safe = re.sub(r"[^A-Za-z0-9_]", "_", graph_name or self.graph_name)
        req_lower = [lbl.lower() for lbl in (req_labels or [])]
        bind_vars: dict[str, Any] = {"q": query_text, "k": k}
        label_clause = ""
        if req_lower:
            op_cond = (
                "LENGTH(INTERSECTION(all_lbls, @req_labels)) == LENGTH(@req_labels)"
                if self.filter_strategy == "AND"
                else "LENGTH(INTERSECTION(all_lbls, @req_labels)) > 0"
            )
            label_clause = (
                "  LET all_lbls = (FOR l IN APPEND(doc.category_labels || [], doc.service_labels || []) RETURN LOWER(l))\n"
                f"  FILTER {op_cond}\n"
            )
            bind_vars["req_labels"] = req_lower
        aql = f"""
        FOR doc IN `{safe}_BM25_VIEW`
          SEARCH ANALYZER(doc.text IN TOKENS(@q, 'text_en'), 'text_en')
{label_clause}          SORT BM25(doc) DESC
          LIMIT @k
          RETURN {{
            chunk_id: doc._key,
            document_id: doc.file_id,
            document_name: doc.file_name,
            url: doc.url,
            text: doc.text,
            original_text: doc.original_text,
            language: doc.language,
            locator: doc.locator,
            graph_name: doc.graph_name,
            category_labels: doc.category_labels,
            service_labels: doc.service_labels,
            embedding: doc.embedding,
            metadata: doc.metadata,
            bm25_score: BM25(doc)
          }}
        """
        return self._aql(aql, bind_vars)

    def _matches_labels(
        self,
        category_labels: list[str],
        service_labels: list[str],
        required: list[str],
    ) -> bool:
        if not required:
            return True
        doc_set = {lbl.lower() for lbl in category_labels} | {lbl.lower() for lbl in service_labels}
        req_set = {lbl.lower() for lbl in required}
        if self.filter_strategy == "AND":
            return req_set.issubset(doc_set)
        return bool(doc_set & req_set)

    def hybrid_search(
        self,
        query: str,
        *,
        k: int = 10,
        fetch_k: int = 20,
        search_start: str = "chunk",
        graph_name: str = "GRAPH",
        dense_weight: float = 0.6,
        lexical_weight: float = 0.4,
        rrf_k: int = 60,
        score_threshold: float = 0.0,
        enable_traversal: bool = False,
        traversal_max_returned: int = 5,
    ) -> list[RetrievedChunk]:
        decoded = decode_search_start(search_start)
        base_graphs = list(decoded.graphs) if decoded.graphs else [graph_name]
        target_graphs = list(dict.fromkeys(base_graphs))
        if decoded.no_legacy:
            target_graphs = [g for g in target_graphs if g != "GRAPH"]
        if not target_graphs:
            return []
        sticky_graphs = set(decoded.sticky) & set(target_graphs)

        q_vec = self._embed(query)
        cand_map: dict[str, dict[str, Any]] = {}
        bm25_ranks: dict[str, int] = {}
        bm25_raw: dict[str, float] = {}
        req_labels_lower = [lbl.lower() for lbl in decoded.labels]
        dense_cap = max(fetch_k * 25, 5000)

        for g in target_graphs:
            safe = re.sub(r"[^A-Za-z0-9_]", "_", g)
            self._known_graphs.add(safe)
            # 1. ArangoSearch BM25 view query (label filter runs before LIMIT so non-matching drafts never starve hits).
            try:
                bm25_rows = self.query_bm25_view(
                    query,
                    k=max(fetch_k, k * 2),
                    graph_name=safe,
                    req_labels=decoded.labels or None,
                )
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404:
                    bm25_rows = []
                else:
                    raise
            for rank_idx, row in enumerate(bm25_rows, start=1):
                cid = str(row.get("chunk_id") or row.get("_key"))
                cat_labels = list(row.get("category_labels") or row.get("categoryLabels") or [])
                svc_labels = list(row.get("service_labels") or row.get("serviceLabels") or [])
                if not self._matches_labels(cat_labels, svc_labels, decoded.labels):
                    continue
                cand_map[cid] = row
                bm25_ranks[cid] = min(bm25_ranks.get(cid, rank_idx), rank_idx)
                bm25_raw[cid] = max(bm25_raw.get(cid, 0.0), float(row.get("bm25_score") or 0.0))

            # 2. Label-filtered collection scan for dense TEI vector similarity (ArangoDB 3.11 Apache-2.0, up to 5,000/graph).
            try:
                if req_labels_lower:
                    op_cond = (
                        "LENGTH(INTERSECTION(all_lbls, @req_labels)) == LENGTH(@req_labels)"
                        if self.filter_strategy == "AND"
                        else "LENGTH(INTERSECTION(all_lbls, @req_labels)) > 0"
                    )
                    dense_aql = (
                        f"FOR doc IN `{safe}_SOURCE` "
                        "LET all_lbls = (FOR l IN APPEND(doc.category_labels || [], doc.service_labels || []) RETURN LOWER(l)) "
                        f"FILTER {op_cond} "
                        "LIMIT @lim RETURN doc"
                    )
                    dense_pool = self._aql(dense_aql, {"req_labels": req_labels_lower, "lim": dense_cap})
                else:
                    dense_pool = self._aql(
                        f"FOR doc IN `{safe}_SOURCE` LIMIT @lim RETURN doc",
                        {"lim": dense_cap},
                    )
                for row in dense_pool:
                    cid = str(row.get("chunk_id") or row.get("_key"))
                    cat_labels = list(row.get("category_labels") or row.get("categoryLabels") or [])
                    svc_labels = list(row.get("service_labels") or row.get("serviceLabels") or [])
                    if not self._matches_labels(cat_labels, svc_labels, decoded.labels):
                        continue
                    cand_map.setdefault(cid, row)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 404:
                    raise

        if not cand_map:
            return []

        dense_scores = {
            cid: max(0.0, cosine_similarity(q_vec, list(row.get("embedding") or [])))
            for cid, row in cand_map.items()
        }
        dense_ordered = sorted(dense_scores, key=lambda c: dense_scores[c], reverse=True)
        dense_ranks = {cid: idx for idx, cid in enumerate(dense_ordered, start=1)}
        max_bm25 = max(bm25_raw.values(), default=1.0) or 1.0

        scored: list[RetrievedChunk] = []
        for cid, row in cand_map.items():
            d_score = dense_scores.get(cid, 0.0)
            l_score = bm25_raw.get(cid, 0.0) / max_bm25 if cid in bm25_raw else 0.0
            rrf = (
                dense_weight / (rrf_k + dense_ranks[cid])
                + (lexical_weight / (rrf_k + bm25_ranks[cid]) if cid in bm25_ranks else 0.0)
            )
            combined = 0.5 * (dense_weight * d_score + lexical_weight * l_score) + 0.5 * min(1.0, rrf * (rrf_k + 1))
            if sticky_graphs and row.get("graph_name") in sticky_graphs:
                combined = min(1.0, combined + 0.08)
            scored.append(
                RetrievedChunk(
                    chunk_id=cid,
                    document_id=str(row.get("document_id") or row.get("file_id") or ""),
                    document_name=str(row.get("document_name") or row.get("file_name") or ""),
                    url=str(row.get("url") or f"/v1/documents/{row.get('document_id')}/source"),
                    text=str(row.get("text") or ""),
                    original_text=str(row.get("original_text") or row.get("text") or ""),
                    original_language=str(row.get("original_language") or row.get("language") or "en"),
                    locator=str(row.get("locator") or "chunk:0"),
                    graph_name=str(row.get("graph_name") or graph_name),
                    categoryLabels=list(row.get("category_labels") or row.get("categoryLabels") or []),
                    serviceLabels=list(row.get("service_labels") or row.get("serviceLabels") or []),
                    dense_score=round(d_score, 4),
                    lexical_score=round(l_score, 4),
                    score=round(min(1.0, combined), 4),
                    metadata=dict(row.get("metadata") or {}),
                )
            )

        scored.sort(key=lambda item: item.score, reverse=True)
        if score_threshold > 0.0:
            scored = [item for item in scored if item.score >= score_threshold]
        top = scored[:k]
        if enable_traversal and top and traversal_max_returned > 0:
            seen_ids = {c.chunk_id for c in top}
            extras: list[RetrievedChunk] = []
            for g in target_graphs:
                safe = re.sub(r"[^A-Za-z0-9_]", "_", g)
                seed_ids = [c.chunk_id for c in top if c.graph_name == safe]
                if not seed_ids:
                    continue
                try:
                    neighbors = self._aql(
                        f"LET ents = UNIQUE(FOR e IN `{safe}_EDGES` FILTER e.source_chunk_id IN @seeds RETURN e.entity) "
                        f"LET n_ids = UNIQUE(FOR e2 IN `{safe}_EDGES` FILTER e2.entity IN ents AND e2.source_chunk_id NOT IN @seeds RETURN e2.source_chunk_id) "
                        f"FOR doc IN `{safe}_SOURCE` FILTER doc.chunk_id IN n_ids LIMIT @lim RETURN doc",
                        {"seeds": seed_ids, "lim": traversal_max_returned},
                    )
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code == 404:
                        neighbors = []
                    else:
                        raise
                for row in neighbors:
                    cid = str(row.get("chunk_id") or row.get("_key"))
                    if cid in seen_ids:
                        continue
                    cat_labels = list(row.get("category_labels") or row.get("categoryLabels") or [])
                    svc_labels = list(row.get("service_labels") or row.get("serviceLabels") or [])
                    if not self._matches_labels(cat_labels, svc_labels, decoded.labels):
                        continue
                    seen_ids.add(cid)
                    extras.append(
                        RetrievedChunk(
                            chunk_id=cid,
                            document_id=str(row.get("document_id") or row.get("file_id") or ""),
                            document_name=str(row.get("document_name") or row.get("file_name") or ""),
                            url=str(row.get("url") or f"/v1/documents/{row.get('document_id')}/source"),
                            text=str(row.get("text") or ""),
                            original_text=str(row.get("original_text") or row.get("text") or ""),
                            original_language=str(row.get("original_language") or row.get("language") or "en"),
                            locator=str(row.get("locator") or "chunk:0"),
                            graph_name=str(row.get("graph_name") or safe),
                            categoryLabels=cat_labels,
                            serviceLabels=svc_labels,
                            dense_score=0.0,
                            lexical_score=0.0,
                            score=round(max(0.15, (top[-1].score - 0.05) if top else 0.15), 4),
                            metadata={**dict(row.get("metadata") or {}), "via_traversal": True},
                        )
                    )
                    if len(extras) >= traversal_max_returned:
                        break
                if len(extras) >= traversal_max_returned:
                    break
            top.extend(extras)
        return top


def build_knowledge_store(
    *,
    db_path: str | Path = ":memory:",
    filter_strategy: str = "OR",
    graph_name: str = "GRAPH",
    runtime_mode: str | None = None,
) -> KnowledgeStore:
    """Instantiate SQLiteHybridStore (local) or ArangoHybridStore (opea) with NO silent fallback."""
    mode = (runtime_mode or os.getenv("GENIE_RUNTIME_MODE", "local")).strip().lower()
    if mode == "opea":
        arango_url = os.getenv("ARANGO_URL", "").strip()
        if not arango_url:
            raise RuntimeError(
                "GENIE_RUNTIME_MODE=opea requires ARANGO_URL to be set (no silent fallback to SQLite)."
            )
        return ArangoHybridStore(
            url=arango_url,
            graph_name=graph_name,
            filter_strategy=filter_strategy,
        )
    if mode != "local":
        raise RuntimeError(f"Unsupported GENIE_RUNTIME_MODE='{mode}'. Expected 'local' or 'opea'.")
    return SQLiteHybridStore(db_path=db_path, filter_strategy=filter_strategy)
