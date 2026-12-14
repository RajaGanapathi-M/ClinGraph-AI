
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/+$/, "");

let demoToken = "";

async function request(path, options = {}) {

  async function sendRequest() {
    const headers = new Headers(options.headers || {});

    if (demoToken) {
      headers.set("X-Demo-Token", demoToken);
    }

    return fetch(API + path, {
      ...options,
      headers,
      redirect: "error"
    });
  }

  let response = await sendRequest();

  // Request evaluator access token
  if (response.status === 401) {
    demoToken = "";

    const enteredToken = window.prompt(
      "Enter ClinGraph AI demo access token"
    );

    if (!enteredToken?.trim()) {
      throw new Error("Demo access token is required.");
    }

    demoToken = enteredToken.trim();

    response = await sendRequest();
  }

  if (response.status === 401) {
    demoToken = "";
    throw new Error("Invalid demo access token.");
  }

  if (!response.ok) {
    throw new Error(
      "Backend request failed (" + response.status + ")"
    );
  }

  return response.json();
}

function App() {
  const [stats, setStats] = useState(null);
  const [q, setQ] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [graph, setGraph] = useState(null);

  useEffect(() => {
    request("/api/stats")
      .then(setStats)
      .catch(() => {});
  }, []);

  // Search and LLM answer generation
  async function submit(e) {
    e.preventDefault();

    if (busy || q.trim().length < 3) return;

    setBusy(true);
    setError("");
    setResult(null);
    setGraph(null);

    try {
      const data = await request("/api/search", {
        method: "POST",

        headers: {
          "Content-Type": "application/json"
        },

        body: JSON.stringify({
          question: q.trim(),
          limit: 5,
          use_llm: true
        })
      });

      setResult(data);

    } catch (e) {
      setError(e.message);

    } finally {
      setBusy(false);
    }
  }

  // Knowledge Graph provenance
  async function openGraph(id) {
    try {
      setGraph(
        await request(
          "/api/graph/" + encodeURIComponent(id)
        )
      );
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <>
      {/* Header */}

      <header>
        <div className="brand">
          <span className="logo">CG</span>

          <div>
            ClinGraph <b>AI</b>
            <small>ICMR evidence explorer</small>
          </div>
        </div>

        <span className="status">
          {stats
            ? "● Database connected"
            : "○ Database not confirmed"}
        </span>
      </header>

      <main>

        {/* Hero Section */}

        <div className="eyebrow">
          KNOWLEDGE GRAPH / RESEARCH PROTOTYPE
        </div>

        <h1>
          Find the right guideline.
          <br />
          <em>Trace every result.</em>
        </h1>

        <p className="lead">
          Search ICMR workflows and clinical guideline
          sources using hybrid retrieval and source-linked
          evidence.
        </p>

        {/* Knowledge Graph Statistics */}

        <section className="metrics">

          {[
            ["Graph nodes", stats?.total_nodes],
            ["Source nodes", stats?.structural_nodes],
            ["Documents", stats?.ready_documents],
            ["Evidence blocks", stats?.counts?.EvidenceChunk],
            ["Embeddings", stats?.embedded_chunks]
          ].map(([label, value]) => (

            <article key={label}>
              <small>{label}</small>

              <strong>
                {value == null
                  ? "—"
                  : value.toLocaleString()}
              </strong>
            </article>

          ))}

        </section>

        {/* Question Input */}

        <form onSubmit={submit}>

          <label htmlFor="q">
            Search clinical guideline sources
          </label>

          <div className="search">

            <input
              id="q"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Which ICMR guideline discusses hypertension?"
              maxLength={1000}
              minLength={3}
              required
            />

            <button type="submit" disabled={busy}>
              {busy ? "Searching…" : "Search →"}
            </button>

          </div>

          <div className="suggestions">

            {[
              "Hypertension in adults",
              "Atrial fibrillation guideline",
              "Chronic kidney disease guideline"
            ].map((s) => (

              <button
                type="button"
                key={s}
                onClick={() => setQ(s)}
              >
                {s}
              </button>

            ))}

          </div>

        </form>

        <aside>
          Research and document lookup only. Do not enter
          patient names or personal medical information.
          When a cloud model is configured, questions and
          retrieved evidence may be sent to that provider.
          Verify the original PDF, publication version and
          complete clinical workflow before relying on any
          source.
        </aside>

        {/* Error Handling */}

        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}

        {/* Search Results */}

        {result && (

          <section className="results">

            <h2>
              {result.status === "success"
                ? "Ranked evidence"
                : "No matching source"}
            </h2>

            <p>
              {result.reason} · Intent: {result.intent}
            </p>

            {/* Backend Warnings */}

            {(result.warnings || []).map((w, i) => (

              <p className="warning" key={i}>
                {w}
              </p>

            ))}

            {/* NEW: LLM Generated Answer */}

            {result.answer_status === "generated" &&
              result.answer && (

              <article className="result">

                <div className="meta">
                  <span>AI GENERATED ANSWER</span>
                  <span>{result.answer_model}</span>
                </div>

                <h3>ICMR Guideline Summary</h3>

                <p
                  className="excerpt"
                  style={{ whiteSpace: "pre-wrap" }}
                >
                  {result.answer}
                </p>

                <h4>Source References</h4>

                {(result.answer_sources || []).map(
                  (source) => (

                    <div key={source.number}>

                      <p>
                        <a
                          href={source.citation}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          [{source.number}] {source.title}
                          {" — Page "}
                          {source.page}
                        </a>
                      </p>

                      <div className="tags">

                        <span>
                          {source.source_verified
                            ? "Source verified"
                            : "Source authenticity pending"}
                        </span>

                        {source.historical && (
                          <span>Historical source</span>
                        )}

                      </div>

                    </div>

                  )
                )}

                <br />

                <small>
                  AI-generated educational research summary.
                  Not clinically validated. Verify every claim
                  against the original ICMR guideline.
                </small>

              </article>

            )}

            {/* NEW: GraphRAG Fallback */}

            {result.status === "success" &&
              result.answer_mode === "graphrag_fallback" && (

              <article className="result">

                <div className="meta">
                  <span>KNOWLEDGE GRAPH FALLBACK</span>
                  <span>GraphRAG</span>
                </div>

                <h3>Retrieved Guideline Evidence</h3>

                <p>
                  A generated answer is not available.
                  Showing the original ICMR evidence and
                  source references below.
                </p>

              </article>

            )}

            {/* Original Ranked Evidence Results */}

            {(result.results || []).map((r, i) => (

              <article className="result" key={r.id}>

                <div className="meta">

                  <span>
                    {String(i + 1).padStart(2, "0")}
                    {" / "}
                    {r.source_kind}
                  </span>

                  <span>PDF PAGE {r.page}</span>

                </div>

                <h3>{r.title}</h3>

                <p className="excerpt">
                  {r.excerpt}
                </p>

                <div className="tags">

                  {(r.methods || []).map((m) => (
                    <span key={m}>{m}</span>
                  ))}

                  {r.historical_source && (
                    <span>Historical source</span>
                  )}

                  <span>
                    {r.source_verified
                      ? "Source verified"
                      : "Source authenticity pending"}
                  </span>

                </div>

                <footer>

                  {r.citation && (
                    <a
                      href={r.citation}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Open source PDF ↗
                    </a>
                  )}

                  <button
                    type="button"
                    onClick={() => openGraph(r.id)}
                  >
                    Explore graph
                  </button>

                </footer>

              </article>

            ))}

          </section>

        )}

        {/* Existing Knowledge Graph Visualization */}

        {graph && (

          <section className="graph">

            <h2>Evidence provenance</h2>

            <div className="path">

              <div>
                {graph.title}
                <small>Document</small>
              </div>

              <b>→</b>

              <div>
                Page {graph.page}
                <small>PDF page</small>
              </div>

              <b>→</b>

              <div>
                Evidence
                <small>Source block</small>
              </div>

            </div>

            <div className="tags">

              {(graph.terms || []).map((t) => (
                <span key={t}>{t}</span>
              ))}

            </div>

          </section>

        )}

      </main>

      <div className="bottom">
        ClinGraph AI · Evidence-first research prototype
        · Not clinically validated
      </div>

    </>
  );
}

createRoot(document.getElementById("root")).render(<App />);
