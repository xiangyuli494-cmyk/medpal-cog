"""v1.1 修复 diff：废弃无原文支持的边、换源、补有依据的新边，并保留理由清单。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-server"))

import ontology_repair as repair  # noqa: E402
import store  # noqa: E402


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    monkeypatch.setattr(store, "DATA_DIR", data_dir)
    monkeypatch.setattr(store, "DB_PATH", db)
    monkeypatch.setenv("MEDPAL_DB", str(db))
    store.connect().close()
    return db, data_dir


def _add(conn, head, rel, tail, asset="AST-T0", anchor="AST-T0#p1", conf=0.8):
    store.add_triple(
        conn,
        {
            "head": head,
            "rel": rel,
            "tail": tail,
            "confidence": conf,
            "provenance": {"asset_id": asset, "anchor_id": anchor},
            "standard": {},
        },
        version="v1.0",
    )


def test_repair_deprecates_resources_and_adds(fresh_db, monkeypatch, tmp_path):
    conn = store.connect()
    # 无来源、应废弃
    _add(
        conn,
        {"id": "K21", "type": "Disease", "label": "胃食管反流病"},
        "has_symptom",
        {"id": "SYM-HEART", "type": "Symptom", "label": "烧心"},
    )
    # 关系成立但锚点错、应换源
    _add(
        conn,
        {"id": "K27", "type": "Disease", "label": "消化性溃疡"},
        "belongs_to_dept",
        {"id": "DEP-GI", "type": "Department", "label": "消化内科"},
    )
    store.snapshot(conn, "v1.0", "test")
    conn.close()

    monkeypatch.setattr(repair, "REASONS", tmp_path / "reasons.json")
    res = repair.apply()
    assert res["ok"], res
    assert res["version"] == "v1.1"
    assert res["deprecated"] == 1, res
    assert res["revised"] == 1, res
    assert res["added"] == 3, res

    conn = store.connect()
    old = conn.execute(
        "SELECT status FROM triple WHERE head_id='K21' AND rel='has_symptom'"
    ).fetchone()
    moved = conn.execute(
        "SELECT asset_id, anchor_id FROM triple WHERE head_id='K27' AND rel='belongs_to_dept'"
    ).fetchone()
    new = conn.execute(
        "SELECT anchor_id FROM triple WHERE head_id='K27' "
        "AND rel='has_symptom' AND tail_id='SYM-EPI'"
    ).fetchone()
    cur = store.current_version(conn)
    conn.close()
    assert old["status"] == "removed"
    assert (moved["asset_id"], moved["anchor_id"]) == (
        "AST-2026-5c2a0d",
        "AST-2026-5c2a0d#s2.p1.c1",
    )
    assert new["anchor_id"] == "AST-2026-000137#s2.p1.c2"
    assert cur["version"] == "v1.1"

    reasons = json.loads((tmp_path / "reasons.json").read_text(encoding="utf-8"))
    actions = {r["action"] for r in reasons["items"]}
    assert {"deprecate", "revise", "new"} <= actions, reasons
    assert all("why" in r for r in reasons["items"]), reasons


def test_repair_is_idempotent(fresh_db, monkeypatch, tmp_path):
    conn = store.connect()
    _add(
        conn,
        {"id": "K27", "type": "Disease", "label": "消化性溃疡"},
        "belongs_to_dept",
        {"id": "DEP-GI", "type": "Department", "label": "消化内科"},
    )
    store.snapshot(conn, "v1.0", "test")
    conn.close()
    monkeypatch.setattr(repair, "REASONS", tmp_path / "reasons.json")
    assert repair.apply()["ok"]
    again = repair.apply()
    assert again.get("already") is True, again