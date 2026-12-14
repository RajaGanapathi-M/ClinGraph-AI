# ClinGraph AI

**Knowledge Graph-Based Clinical Q&A using ICMR Standard Treatment Workflows and Clinical Guidelines**

Research prototype | Python · FastAPI · React · Neo4j · PyTorch · Hybrid GraphRAG

## 1. Project overview

ClinGraph AI retrieves relevant Indian Council of Medical Research (ICMR) Standard Treatment Workflows (STWs) and clinical guidelines in response to natural-language questions. It builds a source-linked knowledge graph from PDF documents, combines lexical and semantic retrieval with graph search and reranking, and presents ranked evidence with document titles, page numbers, source links and graph provenance. An optional cloud LLM generates educational summaries from retrieved evidence; the original evidence remains available if generation fails.

This project is intended for guideline research and document lookup, not patient-specific diagnosis, treatment or clinical decision support. It is not clinically validated. Do not enter patient names or personal medical information. Always consult the original source and check its version, full context and applicability.

## 2. Task requirements and recorded achievements

| Requirement | Implementation / recorded result |
| --- | --- |
| Knowledge graph-based clinical Q&A | Neo4j-backed hybrid GraphRAG pipeline with optional generative summaries |
| Official ICMR STWs and clinical guidelines | 173 documents downloaded from catalogued ICMR URLs (159 STWs and 14 guidelines); independent source/version verification pending |
| More than 14,000 injected nodes | 111,698 total nodes, including 21,460 structural source nodes |
| Retrieve correct guidelines according to the question | 85.71% Top-1 and 88.10% Top-5 retrieval on a 47-question regression benchmark |
| Source traceability | PDF URL, page, block bounding box, document hash and graph provenance |

The recorded structural node count alone exceeds the required 14,000-node threshold. These results are from the developer's local execution and are provided as JSON reports, not as a live database. Some test questions failed; the benchmark does not establish independent clinical accuracy.

## 3. Recorded knowledge graph statistics

| Node category | Count |
| --- | ---: |
| Document | 173 |
| Page | 1,168 |
| EvidenceChunk | 20,119 |
| LexicalTerm | 25,454 |
| ClinicalConcept (model-derived candidate) | 14,604 |
| EntityMention | 50,180 |
| **Total nodes** | **111,698** |

| Additional metric | Recorded value |
| --- | ---: |
| Structural nodes (documents + pages + evidence) | 21,460 |
| Relationships | 401,988 |
| Ready documents | 173 |
| Embedded evidence chunks | 20,119 / 20,119 |
| Orphan nodes | 0 |
| Incomplete documents | 0 |
| `node_target_met` | true |
| `clinical_validation_completed` | false |

Evidence: [`data/graph/graph_stats.json`](data/graph/graph_stats.json). The earlier `ingestion_summary.json` records the graph before NER and embedding enrichment.

## 4. System architecture

```text
ICMR source catalog and PDF downloads
              |
PDF validation, hashing and layout-aware extraction (PyMuPDF)
              |
Neo4j knowledge graph + lexical terms + biomedical NER
              |
BGE semantic embeddings / Neo4j vector index
              |
User question -> React -> FastAPI /api/search
              |
Query normalization + intent detection
              |
Hybrid retrieval (full-text, title, vector, graph and concept search)
              |
Rank fusion + MiniLM cross-encoder reranking
              |
Ranked ICMR evidence and PDF citations
              |
Optional cloud LLM -> citation and supporting-quote checks
              |
Research summary OR original GraphRAG evidence fallback
```

### Knowledge graph schema

All graph nodes use the common `CGNode` label and a deterministic identifier. The primary evidence relationships are:

```text
(CGDocument)-[:HAS_PAGE]->(CGPage)
(CGPage)-[:HAS_EVIDENCE]->(CGEvidence)
(CGEvidence)-[:MENTIONS_TERM]->(CGTerm)
(CGEvidence)-[:CONTAINS_MENTION]->(CGMention)
(CGMention)-[:REFERS_TO]->(CGConcept)
```

These edges describe provenance, lexical mentions and model-derived entity associations. They do not establish clinically validated treatment or causal relationships. The graph retains document hashes, page numbers and source-block bounding boxes.

### Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, Vite |
| Backend | Python, FastAPI, Uvicorn |
| Database | Neo4j 5.26, Docker Compose |
| PDF extraction | PyMuPDF |
| Semantic retrieval | `BAAI/bge-small-en-v1.5` (384-dimensional normalized embeddings) |
| Biomedical NER | `d4data/biomedical-ner-all` (PyTorch/Transformers, candidate score threshold 0.85) |
| Reranking | `cross-encoder/ms-marco-MiniLM-L6-v2` |
| Generative Q&A | Optional configurable HTTPS OpenAI-compatible cloud client |
| Evaluation | Regression question/title matching, ranking metrics, abstention and latency |

## 5. Project structure

```text
ClinGraph_AI/
├── backend/
│   ├── app/
│   │   ├── core/          # Neo4j connection and text normalization
│   │   ├── ingestion/     # Source download and graph construction
│   │   ├── graph/         # Schema, embeddings, NER and statistics
│   │   ├── retrieval/     # Hybrid retrieval
│   │   ├── services/      # Models, cloud client and answer generator
│   │   ├── evaluation/    # Retrieval benchmark
│   │   └── main.py        # FastAPI endpoints
│   ├── tests/
│   ├── .env.example
│   ├── requirements.txt
│   └── requirements-ai.txt
├── frontend/              # React source, CSS and npm manifests
├── data/
│   ├── official_corpus/   # Catalog, download report and regression questions
│   └── graph/             # Recorded statistics and evaluation reports
├── docs/architecture.md
├── scripts/setup-windows.ps1
├── docker-compose.yml
└── README.md
```

## 6. Installation and database reconstruction (Windows)

### Prerequisites

- Python 3.12 (3.11 is an alternative)
- Node.js 20 or 22 and npm
- Docker Desktop running with Linux containers
- Internet access for dependency installation, ICMR PDFs and pretrained model downloads
- Sufficient disk space and memory for the corpus and model cache; CPU inference is supported

Extract the submission ZIP into a new folder and open that folder in VS Code. Run the following in PowerShell **from the extracted project root**:

```powershell
Copy-Item backend\.env.example backend\.env
code backend\.env
```

Set `NEO4J_PASSWORD` to a new private local password of at least eight characters. For Compose simplicity avoid `$`, `#` and spaces. Keep the default `NEO4J_URI=bolt://127.0.0.1:7688`, username `neo4j` and database `neo4j`. Cloud inference is disabled in the submitted template. Never commit or submit the actual `.env` file.

```powershell
docker compose --env-file backend/.env up -d
docker compose --env-file backend/.env ps
docker compose --env-file backend/.env logs --tail 30 neo4j
```

Confirm Neo4j logs show that the server has started. The project uses browser port 7475 and Bolt port 7688, mapped to the container's 7474 and 7687. If those host ports conflict, adjust the Compose mappings and backend URI together. Use the same Compose project name for all commands. An existing database volume retains its original password; editing `.env` does not reset it. Do not delete existing volumes.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-ai.txt
python -m pip check
python -m app.graph.schema
```

If AI dependencies are unavailable, use `requirements.txt` instead and set `ENABLE_VECTOR=0` and `ENABLE_RERANKER=0`; lexical, title and graph retrieval remain available. This reduced configuration does not reproduce the full enriched results.

### Reconstruct the graph from ICMR PDFs (recommended)

The populated database and downloaded PDFs are **not included** in this source-code submission. From `backend` with the virtual environment active, run:

```powershell
python -m app.ingestion.download_official_sources --list
python -m app.ingestion.download_official_sources --all
python -m app.ingestion.build
python -m app.graph.stats
```

Then generate embeddings and biomedical entities to reproduce the enriched graph:

```powershell
python -m app.graph.embed_evidence
python -m app.graph.enrich_entities
python -m app.graph.stats
```

The model weights download on first use. Both enrichment jobs can resume completed records. CPU processing of the full corpus can be substantial. Download and extraction results may differ when official files are unavailable or updated. The supplied reports are historical snapshots and are overwritten by the corresponding scripts; retain a copy before rebuilding if comparison is needed.

The downloader accepts HTTPS ICMR-domain URLs, rejects redirects, checks PDF readability and records SHA-256 hashes. The source catalog was supplied by the reference project rather than obtained from a new official crawl. A reference hash match does not automatically authenticate a source. Image-only pages are not OCR-processed, and clinical flowchart context requires visual review.

### Alternative reference-import route (optional)

If the evaluator already has the attributed `ICMR-Clinical-QA Dharshan.zip` or its `clinical.sqlite3`, the importer also supports a read-only reference route. The reference archive is not included. Use a separate fresh graph rather than mixing this route with overlapping locally extracted PDF documents.

```powershell
python -m app.ingestion.build --reference "PATH_TO_REFERENCE_ARCHIVE_OR_SQLITE"
python -m app.graph.stats
```

This route reuses reference evidence and does not independently authenticate original PDFs. The recorded 111,698-node result above came from the local PDF extraction and enrichment route, not this reference import.

## 7. Run the application

In the backend terminal, with `.venv` active:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open a second terminal at the extracted project root:

```powershell
cd frontend
npm install
npm run dev
```

| Interface | Local URL |
| --- | --- |
| React UI | http://127.0.0.1:5173 |
| Swagger API docs | http://127.0.0.1:8000/docs |
| Health check | http://127.0.0.1:8000/api/health |
| Graph statistics | http://127.0.0.1:8000/api/stats |
| Neo4j Browser | http://localhost:7475 |

Use the Vite URL printed by the terminal; the default API CORS configuration permits the two localhost variants of port 5173. Stop conflicting applications or update the development configuration if a different port is needed.

Example research queries:

- Which ICMR guideline discusses hypertension in adults?
- Find the ICMR workflow for chronic kidney disease.
- Which guideline covers diabetic retinopathy screening?
- How can I repair a bicycle chain? (out-of-scope abstention example)

## 8. Optional LLM-generated Q&A and fallback

The current implementation is not limited to LLM source selection. `backend/app/services/answer_generator.py` implements evidence-conditioned educational summary generation, and `backend/app/services/llm_client.py` implements the configurable cloud client. The React UI requests `use_llm: true` and renders generated answers, source references and fallback evidence.

The supplied `.env.example` intentionally contains disabled cloud inference and no secret keys. The evaluator can use the complete default GraphRAG pipeline without an API key. Optional provider configuration is reserved for eligible evaluators using authorized access and permitted research use, subject to the provider's age, privacy, billing and use restrictions. The client expects an HTTPS OpenAI-compatible chat-completions service; provider-specific model and parameter compatibility must be checked separately. The configuration fields are `ENABLE_LLM`, `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_TIMEOUT`, `LLM_TEMPERATURE` and `LLM_MAX_TOKENS`.

When cloud generation is used, the question and retrieved excerpts with source metadata are transmitted to the configured provider. The generator expects structured claims with numbered citations and supporting quotes. It validates source numbers and quote presence in the retrieved passage. This is not a guarantee that a generated claim is entailed by its quote or medically correct. Missing configuration, failed generation or invalid citations preserve the original ranked evidence. No matching source triggers abstention. Never send personal medical information or expose a secret in a browser, source repository or submission archive.

The developer reported an example Gemini-generated summary in the local UI, and an offline mock generation test and fallback test passed during development. Live provider credentials and access are not included, and general LLM answer accuracy has not been measured. No claim of clinical validation is made.

## 9. API and graph verification

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Check database connectivity |
| GET | `/api/stats` | Read actual graph counts |
| POST | `/api/search` | Retrieve ranked sources and optional summary |
| GET | `/api/graph/{evidence_id}` | Inspect document, page and lexical provenance |

Example `/api/search` request for reproducible retrieval without a cloud key:

```json
{
  "question": "Which ICMR guideline discusses hypertension?",
  "limit": 5,
  "use_llm": false
}
```

In Neo4j Browser, connect using Bolt port 7688 and the local database credentials. Run:

```cypher
MATCH (n:CGNode) RETURN count(n) AS total_nodes;
MATCH (n:CGNode) RETURN n.kind AS kind, count(n) AS total ORDER BY total DESC;
MATCH (a:CGNode)-[r]->(b:CGNode) RETURN count(r) AS relationships;
MATCH (e:CGEvidence) RETURN count(e) AS chunks, count(e.embedding) AS embedded;
SHOW INDEXES YIELD name, state, populationPercent RETURN name, state, populationPercent;
```

Inspect provenance visually:

```cypher
MATCH path=(d:CGDocument {ready:true})-[:HAS_PAGE]->(p:CGPage)-[:HAS_EVIDENCE]->(e:CGEvidence)-[:MENTIONS_TERM]->(t:CGTerm)
RETURN path LIMIT 25;
```

`node_target_met` requires more than 14,000 structural nodes and no incomplete documents. Check the live statistics after reconstruction rather than relying only on the saved reports.

## 10. Evaluation and tests

From `backend` with the virtual environment active and database running:

```powershell
python -m unittest discover -s tests -v
python -m app.evaluation.evaluate_retrieval
```

The included regression benchmark contains 42 in-scope and 5 out-of-scope question/title pairs. It evaluates the retrieval pipeline directly, without LLM generation.

| Metric | Recorded result |
| --- | ---: |
| Top-1 retrieval accuracy | 85.71% (36/42) |
| Top-5 retrieval accuracy | 88.10% (37/42) |
| MRR@5 | 0.8651 |
| Out-of-scope abstention | 100% (5/5) |
| Mean retrieval latency | 2.26 seconds |

See [`data/graph/evaluation_report.json`](data/graph/evaluation_report.json) for individual question results. Five in-scope questions missed the expected document in the top five. This is a regression benchmark based on the reference project's question/title pairs, not an independent clinical test or a measure of generated answer accuracy. Latency depends on the hardware and model cache.

For independent retrieval testing, supply a new JSON list of records with `question` and `expected_title` (null for unsupported questions):

```powershell
python -m app.evaluation.evaluate_retrieval --benchmark path.json
```

The developer's local run demonstrated Neo4j ingestion, enrichment, retrieval, FastAPI and React UI operation. The submitted archive has not been independently rebuilt or clinically validated as a fresh end-to-end deployment.

## 11. Source coverage and known limitations

The recorded download report contains 177 catalog entries: 173 downloaded (159 STWs and 14 guidelines), four failed. Failed entries: Epilepsy; Acute Rheumatic Fever; ICMR Gallbladder Cancer Consensus Guideline; ICMR National Guidelines for Management of Retinoblastoma.

Of the downloaded entries, 171 match the reference checksum, one has no reference checksum and one (Lower Back Pain) differs. All 173 retain `source_verified: false`; the discrepancy and source authenticity/version require independent review. Refer to `data/official_corpus/download_report.json`. Historical versions are flagged where available. Failed downloads are not fabricated.

Additional limitations:

- PDF flowcharts, tables and image-only content may not be fully represented by text extraction; long model inputs may be truncated.
- NER concepts are model-generated candidates, not expert-validated clinical entities or treatment relationships.
- Correct source retrieval does not establish a clinically correct or comprehensive answer.
- No independent clinical accuracy or LLM answer accuracy measurement is claimed.
- The submitted source archive excludes populated Neo4j data, source PDFs, model weights, installed dependencies and private credentials to keep the package portable and small. Reconstruction is required; exact counts can vary with source availability.
- The application is local-only and not an authenticated public clinical service. Do not deploy it for patient care.

## 12. Sources and attribution

- Indian Council of Medical Research: [Standard Treatment Workflows](https://www.icmr.gov.in/standard-treatment-workflows-stws) and [Clinical Guidelines](https://www.icmr.gov.in/guidelines). Original content belongs to ICMR and relevant publishers.
- Reference archive `ICMR-Clinical-QA Dharshan.zip`: source catalog metadata, reference corpus structure, question/title regression pairs and architecture inspiration. The Neo4j implementation is separate; the reference database is not redistributed in this package.
- Models: [BGE Small](https://huggingface.co/BAAI/bge-small-en-v1.5), [MiniLM Cross-Encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2), [Biomedical NER](https://huggingface.co/d4data/biomedical-ner-all). Model weights are not redistributed; refer to their respective model cards and licenses.
