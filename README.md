
# Tamil Nadu Paddy Agricultural Schemes Advisor

A Streamlit chatbot for exploring historical paddy schemes listed on the [TNAU Agritech Portal](https://agritech.tnau.ac.in/expert_system/paddy/Schemes.html#cs). Users can ask questions in English, Tamil and Tanglish, inspect retrieved facts, and explore scheme relationships in Neo4j.

**Historical information only.** Verify eligibility, amounts and contacts with the relevant department before applying.

## How the chatbot works

1. `scrape.py` extracts Tamil Nadu and central scheme information into `schemes.md`. The assignment snapshot contains 21 records and 124 facts.
2. `vector_db.py` converts facts to TF-IDF vectors and stores them in ChromaDB. The app also ranks keyword matches using BM25.
3. `knowledge_graph.py` creates Neo4j nodes and relationships for benefits, areas, officers, eligibility and other facts. `graph_retrieval.py` searches these relationships.
4. `hybrid_rag.py` combines channel rankings by source ID. A fact contributes weight / (60 + rank) per channel. A higher rank or agreement between sources raises the combined score. When both document methods run, their default weights are 0.55 for ChromaDB and 0.45 for BM25. Neo4j has weight 1.
5. `agri_advisor.py` calls `llm.py` to prepare English search terms, invoke the shared retrieval pipeline, generate a response and check cited IDs against the selected evidence. This check does not guarantee factual accuracy.

```mermaid
flowchart TD
    A[TNAU portal] --> B[Markdown facts]
    B --> C[ChromaDB]
    B --> D[BM25]
    B --> E[Neo4j]
    Q[User question] --> F[English search terms]
    F --> C
    F --> D
    F --> E
    C --> G[Weighted rank fusion]
    D --> G
    E --> G
    G --> H[OpenAI answer generation]
    H --> I[Streamlit answer and evidence]
```

## Run locally on macOS or Linux

Use Python 3.12. Local document retrieval runs without API keys. The full pipeline needs a dedicated writable Neo4j database and OpenAI API access.

```bash
git clone https://github.com/pranavvarsh/TN_Agri_Chatbot.git
cd TN_Agri_Chatbot
python3.12 -m venv venv
source venv/bin/activate
python -m pip install --only-binary=bcrypt -r requirements.txt
```

### Quick demo without credentials

Run these commands before configuring any credentials. The app can show retrieved English evidence without a generated response.

```bash
python -m unittest -v test_pipeline
python -m streamlit run agri_advisor.py --server.port 8502
```

Open http://localhost:8502 and ask "NFSM transplanter subsidy". Stop the server with Control+C before restarting with new credentials.

### Full hybrid setup

Create a local file named `.env` in the project folder. Replace the placeholders with your own credentials. Never commit this file.

```dotenv
NEO4J_URI=neo4j+s://YOUR_INSTANCE_ID.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=YOUR_DATABASE_PASSWORD
OPENAI_API_KEY=YOUR_OPENAI_API_KEY
OPENAI_MODEL=gpt-4o-mini
```

Use the Aura database connection URI. Run the connection check and confirm the database name. All Neo4j calls use the account's default database. Use the database connection URI, not the web console address.

The included Markdown is ready to use. To update it, run `python scrape.py` before indexing. Keep ChromaDB and Neo4j on the same snapshot because source IDs depend on fact order. For a changed snapshot, use a fresh graph database to avoid obsolete relationships.

```bash
python neo4j_connection.py
python vector_db.py
python knowledge_graph.py
python -m streamlit run agri_advisor.py --server.port 8502
```

Open [the local app](http://localhost:8502). Questions and selected evidence may be sent to OpenAI and incur charges. Avoid entering personal details.

## Demonstration

Ask **What is the NFSM transplanter subsidy?** In the assignment snapshot, source S42 lists Rs. 70,000 or 50% of the cost, whichever is less. Expand the evidence panels to verify the amount and condition.

Repeat the question with each configuration. Submit a new question after changing the controls.

| Mode | ChromaDB | BM25 | Neo4j |
|---|---|---|---|
| Vector only | On | Off | Off |
| Graph only | Off | Off | On |
| Hybrid | On | On | On |

Open **Knowledge Graph Explorer**, choose NFSM, and filter by PROVIDES to see its benefits. Rankings are relevance indicators, not probabilities. Include the scheme name in each question.

## Reliability checks

Run `python -m unittest -v test_pipeline` from this directory. The 14 tests use the included snapshot, real local ChromaDB and BM25, simulated Neo4j responses and simulated OpenAI failures. No live inference is required. They check ranking, duplicate removal, database failures, missing keys, stale graph data, disabled retrieval, unknown citations and Streamlit rendering.

| Condition | Expected behaviour |
|---|---|
| Missing or empty Markdown | Setup error with instructions to rerun the scraper |
| Neo4j unavailable or stale | Warn and keep any remaining enabled document channels |
| ChromaDB unavailable | Use BM25 or Neo4j when enabled |
| All methods unavailable | Show a message without inventing an answer |
| OpenAI key missing, timeout or unverified citation IDs | Show available excerpts and their IDs |
| Empty results | Ask for a more specific question |

For a live database check after loading Neo4j, run `python hybrid_rag.py`. Inspect the active channels and top source IDs. Run `python llm.py` for a separate end-to-end test that may use paid credits. The sidebar reports the current data counts. Only submit public code and the example configuration. Keep real credentials in the ignored .env file.

## Limits

This small English dataset uses lexical matching. Translations, rankings and generated answers can be wrong. Local fallback works best with English search terms. Each question is processed independently. The figures in this repository are historical and are not current recommendations.

## Verification record

An isolated local run with Neo4j Community 5.26, ChromaDB and BM25 loaded 21 schemes, 127 graph nodes, 124 relationships and 124 document chunks. For “NFSM transplanter subsidy”, all three channels ranked S42 first. Its combined score was 0.032787. This is a single retrieval example, not a measure of overall accuracy. All 12 original regression tests passed in that recorded run. Two additional failure tests have since been added; rerun the suite to verify the updated code. The verification run did not use a paid OpenAI request.