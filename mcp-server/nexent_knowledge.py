"""真实调用 Nexent 原生混合检索，登录会话仅从运行机外部 cookie 文件读取。"""

from __future__ import annotations

import http.cookiejar
import json
import urllib.request


def normalize(payload: dict) -> list[dict]:
    rows = payload.get("results")
    if not isinstance(rows, list):
        raise ValueError("invalid_nexent_results")
    result = []
    for row in rows:
        asset, anchor, content = row.get("asset_id"), row.get("anchor_id"), row.get("content")
        if not asset or not anchor or not isinstance(content, str):
            raise ValueError("missing_source_metadata")
        if not anchor.startswith(asset + "#"):
            raise ValueError("source_anchor_mismatch")
        result.append(
            {
                "asset_id": asset,
                "anchor_id": anchor,
                "title": row.get("title", ""),
                "text": content,
                "source": {
                    "type": row.get("source_type", "unknown"),
                    "path_or_url": row.get("path_or_url"),
                    "text_kind": row.get("text_kind"),
                },
                "score": row.get("score"),
                "index": row.get("index"),
            }
        )
    return result


def search(
    endpoint: str, index: str, cookie_file: str, query: str, top_k: int, weight: float = 0.8
) -> dict:
    if not isinstance(query, str) or not query.strip():
        return {"ok": False, "reason": "empty_query", "hint": "请提供检索词"}
    if not isinstance(top_k, int) or isinstance(top_k, bool) or not 1 <= top_k <= 20:
        return {"ok": False, "reason": "invalid_top_k", "hint": "top_k 必须为1至20"}
    if not index or not cookie_file:
        return {
            "ok": False,
            "reason": "native_kb_not_configured",
            "hint": "配置 KB_INDEX 和 KB_COOKIE_JAR",
        }
    jar = http.cookiejar.MozillaCookieJar(cookie_file)
    jar.load(ignore_discard=True, ignore_expires=True)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar)
    )
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(
            {"query": query, "index_names": [index], "top_k": top_k, "weight_accurate": weight},
            ensure_ascii=False,
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    with opener.open(request, timeout=30) as response:
        payload = json.load(response)
    return {
        "ok": True,
        "query": query,
        "backend": "nexent-native-hybrid",
        "mode": "hybrid",
        "results": normalize(payload),
        "index": index,
        "note": "真实Nexent混合检索；中文采用全文优先权重；引用仍须核对原文与上下文",
    }
