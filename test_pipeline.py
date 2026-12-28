
"""Offline regression checks. No secrets or paid calls needed."""

import os, unittest
from unittest.mock import patch, Mock
from pathlib import Path
from streamlit.testing.v1 import AppTest
from hybrid_rag import retrieve
from llm import ask
import vector_db as db
from knowledge_graph import extract_data

Q = "NFSM transplanter subsidy"
row = dict(
    db.metadata[41],
    id="S42",
    score=10,
    relationship="PROVIDES"
)


class Pipeline(unittest.TestCase):

    def test_snapshot(self):
        facts = extract_data()
        self.assertEqual(len(facts), 124)
        self.assertEqual(
            len(set(r["scheme"] for r in facts)), 21
        )
        self.assertEqual(
            facts,
            [dict(r, id=i) for i, r in zip(db.ids, db.metadata)]
        )

    def test_vector(self):
        self.assertTrue(db.ready(), db.index_error)
        self.assertEqual(
            retrieve(Q, True, False, False)[0][0]["id"],
            "S42"
        )

    def test_keyword(self):
        self.assertEqual(
            retrieve(Q, False, True, False)[0][0]["id"],
            "S42"
        )

    @patch("graph_retrieval.search_graph", return_value=[row])
    def test_fusion(self, _):
        hits, notes, sources = retrieve(Q)
        self.assertFalse(notes)
        self.assertEqual(
            set(hits[0]["scores"]), set(sources)
        )
        self.assertEqual(hits[0]["id"], "S42")
        self.assertAlmostEqual(hits[0]["rrf"], 2 / 61)
        self.assertEqual(
            sum(x["id"] == "S42" for x in hits), 1
        )

    @patch("graph_retrieval.get_driver", side_effect=OSError())
    def test_neo4j_down(self, _):
        rows, notes, active = retrieve(Q)
        self.assertIn("Neo4j", notes[0])
        self.assertNotIn("Neo4j", active)
        self.assertEqual(rows[0]["id"], "S42")

    @patch("graph_retrieval.search_graph", return_value=[row])
    @patch.object(db, "collection", None)
    def test_chroma_down(self, _):
        rows, notes, active = retrieve(Q, lex=False)
        self.assertEqual(active, ["Neo4j"])
        self.assertIn("ChromaDB", notes[0])
        self.assertEqual(rows[0]["id"], "S42")

    @patch(
        "graph_retrieval.search_graph",
        return_value=[dict(row, content="mismatch")]
    )
    def test_stale_graph(self, _):
        self.assertNotIn("Neo4j", retrieve(Q)[2])

    @patch("neo4j_connection.URI", "bolt://localhost:7687")
    @patch("neo4j_connection.USERNAME", "neo4j")
    @patch("neo4j_connection.PASSWORD", "test-only")
    @patch("neo4j_connection.GraphDatabase.driver")
    def test_connection_failure_cleanup(self, factory):
        from neo4j_connection import get_driver

        factory.return_value.verify_connectivity.side_effect = OSError()

        with self.assertRaisesRegex(
            RuntimeError, "Neo4j connection failed"
        ):
            get_driver()

        factory.return_value.close.assert_called_once()

    def test_empty_chroma(self):
        empty = Mock()
        empty.count.return_value = 0

        with patch.object(db, "collection", empty):
            rows, notes, active = retrieve(Q, kg=False)
            self.assertEqual(active, ["BM25"])
            self.assertIn("ChromaDB", notes[0])
            self.assertEqual(rows[0]["id"], "S42")
            empty.query.assert_not_called()

    def test_disabled(self):
        self.assertEqual(
            retrieve(Q, False, False, False)[0], []
        )

    @patch.dict(os.environ, {"OPENAI_API_KEY": ""})
    def test_missing_key(self):
        result = ask(Q, kg=False)
        self.assertFalse(result["ok"])
        self.assertIn("[S42]", result["answer"])

    @patch(
        "llm.model_call",
        side_effect=[
            '{"language":"English","query":"NFSM transplanter subsidy"}',
            TimeoutError(),
        ],
    )
    def test_api_timeout(self, _):
        result = ask(Q, kg=False)
        self.assertFalse(result["ok"])
        self.assertIn("70,000", result["answer"])

    @patch(
        "llm.model_call",
        side_effect=[
            '{"language":"English","query":"NFSM transplanter subsidy"}',
            "Wrong [S999]",
        ],
    )
    def test_unknown_citation(self, _):
        self.assertFalse(ask(Q, kg=False)["ok"])

    @patch.dict(os.environ, {"OPENAI_API_KEY": ""})
    @patch("neo4j_connection.get_driver", side_effect=OSError())
    def test_streamlit(self, _):
        at = AppTest.from_file(
            str(Path(__file__).with_name("agri_advisor.py")),
            default_timeout=30
        ).run()

        self.assertFalse(at.exception)

        at.chat_input[0].set_value(Q).run()

        self.assertFalse(at.exception)

        self.assertIn(
            "[S42]",
            at.session_state["answers"][0]["answer"]
        )


if __name__ == "__main__":
    unittest.main()
