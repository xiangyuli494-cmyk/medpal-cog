import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-server"))
import store  # noqa: E402


def test_inpatient_qualifier_survives_graph_query(tmp_path):
    conn = store.connect(tmp_path / "scope.db")
    scope = {"care_setting": "历史住院路径", "not_a_patient_diagnosis": True}
    store.add_triple(
        conn,
        {
            "head": {"id": "K25.7", "type": "Disease", "label": "慢性胃溃疡"},
            "rel": "requires_exam",
            "tail": {"id": "EX-CBC", "type": "Exam", "label": "血常规"},
            "standard": {"evidence_scope": scope},
        },
    )
    result = store.kg_query(conn, ["K25.7"], max_hops=1)
    assert result["paths"][0]["steps"][0]["evidence_scope"] == scope
    conn.close()
