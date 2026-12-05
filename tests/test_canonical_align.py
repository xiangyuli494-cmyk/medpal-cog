import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-server"))
import store  # noqa: E402


def test_known_code_needs_no_alias_and_preserves_symptom_type(tmp_path):
    conn = store.connect(tmp_path / "code.db")
    store.add_triple(
        conn,
        {
            "head": {"id": "K25.7", "type": "Disease", "label": "慢性胃溃疡"},
            "rel": "has_symptom",
            "tail": {"id": "R10.1", "type": "Symptom", "label": "上腹部痛"},
        },
    )
    result = store.align(conn, "R10.1")
    assert result["ok"] and result["match"] == "exact"
    assert result["resolved_by"] == "canonical_id"
    assert result["entity_type"] == "Symptom" and result["scheme"] == "ICD-10"
    assert not store.align(conn, "R10")["ok"]
    conn.close()
