# SPDX-License-Identifier: Apache-2.0
"""Hybrid dense + BM25 + graph KnowledgeStore with SQLite local and ArangoDB 3.11 OPEA adapters."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from genie_overlay.label_contract import decode_search_start
from genie_overlay.protocol import IngestionLogEntry, RetrievedChunk

_TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-žА-яЁёЇїІіЄєҐґЃѓЌќЅѕЉљЊњЏџ]+")
_EMBED_DIM = 256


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

    def __init__(self, db_path: str | Path = ":memory:", filter_strategy: str = "OR") -> None:
        self.db_path = str(db_path)
        self.filter_strategy = filter_strategy.upper()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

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
        allowed_graphs = set(decoded.graphs) | set(decoded.sticky)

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
            if decoded.sticky and r["graph_name"] in decoded.sticky:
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
    """Production GENIE.AI ArangoDB 3.11 (Apache 2.0) HTTP AQL retriever adapter."""

    def __init__(
        self,
        url: str | None = None,
        db_name: str | None = None,
        user: str | None = None,
        password: str | None = None,
        graph_name: str = "GRAPH",
    ) -> None:
        self.url = (url or os.getenv("ARANGO_URL", "http://arangodb:8529")).rstrip("/")
        self.db_name = db_name or os.getenv("ARANGO_DB_NAME", "_system")
        self.user = user or os.getenv("ARANGO_USER", "root")
        self.password = password or os.getenv("ARANGO_PASSWORD", "")
        self.graph_name = graph_name

    def query_bm25_view(self, query_text: str, k: int = 10) -> list[dict[str, Any]]:
        aql = f"""
        FOR doc IN `{self.graph_name}_BM25_VIEW`
          SEARCH ANALYZER(doc.text IN TOKENS(@q, 'text_en'), 'text_en')
          SORT BM25(doc) DESC
          LIMIT @k
          RETURN {{
            chunk_id: doc._key,
            document_id: doc.file_id,
            document_name: doc.file_name,
            text: doc.text,
            score: BM25(doc)
          }}
        """
        resp = httpx.post(
            f"{self.url}/_db/{self.db_name}/_api/cursor",
            auth=(self.user, self.password),
            json={"query": aql, "bindVars": {"q": query_text, "k": k}},
            timeout=10.0,
        )
        resp.raise_for_status()
        return resp.json().get("result", [])
