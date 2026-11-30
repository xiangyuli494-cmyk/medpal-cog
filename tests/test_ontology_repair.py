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


def test_repair_preserves_generic_test_and_records_mapping_origin(fresh_db, monkeypatch, tmp_path):
    conn = store.connect()
    for code, label in [("EX-36cc73", "幽门螺杆菌检测"), ("EX-HP-BT", "幽门螺杆菌呼气试验")]:
        _add(
            conn,
            {"id": "K27", "type": "Disease", "label": "消化性溃疡"},
            "requires_exam",
            {"id": code, "type": "Exam", "label": label},
        )
    _add(
        conn,
        {"id": "K21", "type": "Disease", "label": "胃食管反流病"},
        "aligned_to_standard",
        {"id": "ICD10-K21", "type": "Standard", "label": "K21"},
    )
    conn.executemany(
        "INSERT INTO alias VALUES (?,?,?,?,?)",
        [
            ("胃食管反流病", "K21", "ICD-10", "Disease", 1.0),
            ("幽门螺杆菌检测", "EX-HP-BT", "local", "Exam", 0.85),
        ],
    )
    store.snapshot(conn, "v1.1", "legacy repair")
    conn.close()
    monkeypatch.setattr(repair, "REASONS", tmp_path / "reasons.json")
    assert repair.apply(version="v1.2")["ok"]
    conn = store.connect()
    generic = repair._row(conn, "K27", "requires_exam", "EX-36cc73")
    specific = repair._row(conn, "K27", "requires_exam", "EX-HP-BT")
    mapping = repair._row(conn, "K21", "aligned_to_standard", "ICD10-K21")
    assert generic is not None
    assert specific["asset_id"] == "AST-2026-000137"
    assert mapping["asset_id"] == "AST-LOCAL-ICD-MAPPING"
    asset = store.get_asset(conn, mapping["asset_id"])
    assert asset["source"]["type"] == "project_mapping"
    assert asset["anchors"][0]["kind"] == "mapping"
    codes = {r[0] for r in conn.execute("SELECT code FROM alias WHERE surface='幽门螺杆菌检测'")}
    assert codes == {"EX-36cc73"}
    assert store.current_version(conn)["version"] == "v1.2"
    conn.close()
    assert repair.apply(version="v1.2").get("already") is True
