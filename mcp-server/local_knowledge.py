"""资产锚点的本地全文检索补全，不依赖向量模型，也不改写原文。

中文按双字片段索引，英文按词索引，使用 SQLite FTS5/BM25 排序。
每次读取当前资产构建连接级临时索引，避免写入业务库或沿用过期缓存。
这是一种可替换的离线检索基线，不代表 Nexent 原生向量知识库。
"""

from __future__ import annotations

import re
import sqlite3


def tokens(text: str) -> list[str]:
    output = []
    for match in re.finditer(r"[\u4e00-\u9fff]+|[a-zA-Z0-9]+", text.lower()):
        word = match.group()
        if re.fullmatch(r"[\u4e00-\u9fff]+", word):
            output.extend(word[i : i + 2] for i in range(len(word) - 1))
        else:
            output.append(word)
    return sorted(set(output))


def search(conn, query: str, top_k: int = 5) -> dict:
    if not isinstance(query, str) or not query.strip():
        return {"ok": False, "reason": "empty_query", "hint": "请提供检索词"}
    if not isinstance(top_k, int) or isinstance(top_k, bool) or not 1 <= top_k <= 20:
        return {"ok": False, "reason": "invalid_top_k", "hint": "top_k 应为 1 至 20 的整数"}
    terms = tokens(query)
    if not terms:
        return {"ok": True, "query": query, "results": [], "backend": "sqlite-fts5-bigram"}
    # A separate in-memory database makes the operation read-only for the source database.
    import json

    index = sqlite3.connect(":memory:")
    index.row_factory = sqlite3.Row
    try:
        index.execute(
            "CREATE VIRTUAL TABLE passages USING fts5(terms, asset UNINDEXED, "
            "anchor UNINDEXED, title UNINDEXED, original UNINDEXED, source UNINDEXED)"
        )
        count = 0
        for row in conn.execute("SELECT asset_id,title,anchors_json,source_json FROM asset"):
            for anchor in json.loads(row["anchors_json"] or "[]"):
                text = anchor.get("text", "").strip()
                if not text or anchor.get("kind") == "mapping":
                    continue
                index.execute(
                    "INSERT INTO passages VALUES (?,?,?,?,?,?)",
                    (
                        " ".join(tokens(text)),
                        row["asset_id"],
                        anchor["anchor_id"],
                        row["title"],
                        text,
                        row["source_json"],
                    ),
                )
                count += 1
        # Tokens contain only letters/digits/Chinese; quoting each term prevents FTS operators.
        expression = " OR ".join('"' + t + '"' for t in terms[:64])
        rows = index.execute(
            "SELECT *,bm25(passages) AS rank FROM passages "
            "WHERE passages MATCH ? ORDER BY rank,asset,anchor LIMIT ?",
            (expression, top_k),
        ).fetchall()
        return {
            "ok": True,
            "query": query,
            "backend": "sqlite-fts5-bigram",
            "mode": "local_fulltext",
            "indexed_passages": count,
            "results": [
                {
                    "asset_id": r["asset"],
                    "anchor_id": r["anchor"],
                    "title": r["title"],
                    "text": r["original"],
                    "source": json.loads(r["source"] or "{}"),
                    "rank": r["rank"],
                }
                for r in rows
            ],
            "note": "本地资产全文检索；无向量模型；命中不等于临床事实验证",
        }
    finally:
        index.close()
