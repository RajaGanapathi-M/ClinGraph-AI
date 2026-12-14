# System overview

Catalog -> HTTPS download / read-only reference import -> hash & source metadata -> layout blocks -> Neo4j document/page/evidence/term graph -> optional PyTorch biomedical candidates and BGE embeddings -> title + fulltext + graph + vector candidate search -> rank fusion and heuristic relevance checks -> optional MiniLM reranking -> page-linked source lookup -> FastAPI -> React.

Graph counts distinguish source-backed structural nodes from lexical terms and unvalidated biomedical candidates. Reference input is not independently authenticated. PDF bounding boxes are block-level coordinates, not precise spans for split blocks. No automated inference of clinical relationships. Source verification, version review, flowchart visual review, independent evaluation and clinical expert validation are distinct remaining tasks.

## Data model

`CGDocument`: id (`doc:` + SHA256), title, URL, source kind, catalog, hash, extraction mode, page count, source verification, historical flag, ready.
`CGPage`: deterministic source/page id, PDF page number, requires_review.
`CGEvidence`: deterministic source-block id, text, bbox, ordinal, part, section, noise, title, lexical terms, optional embeddings, NER status.
`CGTerm`: normalized lexical word. `CGConcept` and `CGMention`: optional NER type, candidate label, source span, confidence.

Ready documents are included in queries; unfinished writes are visible in integrity statistics. Re-run a failed build with the same extraction mode to resume. New upstream versions have a new hash; historical duplicates need curation. No unverified data is automatically marked clinically reviewed.
