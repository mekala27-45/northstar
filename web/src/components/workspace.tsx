"use client";
import { useEffect, useState } from "react";
import {
  asset,
  columnName,
  format,
  humanize,
  type Row,
  type WarehouseTable,
} from "@/lib/types";
import { grammarQuestion } from "@/lib/sql";
import type { GrammarCatalog } from "@/lib/grammar";
import { defaultTables, queryWarehouse } from "@/lib/warehouse";
import { DataGrid } from "./charts";
import { Source, useData } from "./shell";
const snippets = [
  {
    label: "Delivered GMV by month",
    sql: "SELECT DATE_TRUNC('month', purchase_date) AS month,\n       SUM(delivered_gmv) AS delivered_gmv\nFROM metric_orders\nGROUP BY 1\nORDER BY 1",
  },
  {
    label: "Delivery by state",
    sql: "SELECT customer_state,\n       COUNT(*) AS delivered_orders,\n       AVG(CASE WHEN is_late THEN 0.0 ELSE 1.0 END) AS on_time_rate\nFROM metric_orders\nWHERE delivered_order = TRUE\nGROUP BY 1\nORDER BY 2 DESC",
  },
  {
    label: "Category mix",
    sql: "SELECT category,\n       SUM(delivered_gmv) AS delivered_gmv\nFROM metric_orders\nGROUP BY 1\nORDER BY 2 DESC\nLIMIT 15",
  },
];
interface Result {
  rows: Row[];
  columns: string[];
  elapsed?: number;
}
function downloadCsv(result: Result) {
  const text = [
    result.columns,
    ...result.rows.map((row) =>
      result.columns.map((key) => String(row[key] ?? "")),
    ),
  ]
    .map((row) =>
      row.map((value) => `"${value.replaceAll('"', '""')}"`).join(","),
    )
    .join("\n");
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "northstar-query.csv";
  link.click();
  URL.revokeObjectURL(url);
}
function Results({ result }: { result: Result | null }) {
  return (
    <section className="query-result">
      <div className="section-heading">
        <h2>Query result</h2>
        {result && (
          <>
            <span className="quiet">
              {result.rows.length} rows
              {result.elapsed
                ? ` · ${(result.elapsed / 1000).toFixed(2)}s`
                : ""}
            </span>
            <button className="text-button" onClick={() => downloadCsv(result)}>
              Download CSV ↓
            </button>
          </>
        )}
      </div>
      {result ? (
        <DataGrid rows={result.rows} columns={result.columns} />
      ) : (
        <div className="result-empty">
          <span aria-hidden="true">▦</span>
          <p>Your answer will appear here.</p>
          <small>Queries run against the published warehouse.</small>
        </div>
      )}
      <Source />
    </section>
  );
}
export function Explore() {
  const { manifest } = useData();
  const tables = manifest?.warehouse?.tables || defaultTables;
  const [sql, setSql] = useState(snippets[0].sql);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  async function run() {
    setRunning(true);
    setError("");
    try {
      setResult(await queryWarehouse(sql, tables));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setRunning(false);
    }
  }
  return (
    <>
      <div className="workspace-intro">
        <span className="status-label">
          <span className="source-dot" /> LOCAL BROWSER WAREHOUSE
        </span>
        <p>
          The published Parquet marts are queried in your browser with DuckDB.
          Your SQL stays on this device.
        </p>
      </div>
      <div className="explorer-layout">
        <section className="sql-panel">
          <div className="section-heading">
            <h2>Write a query</h2>
            <span className="quiet">DuckDB SQL</span>
          </div>
          <div className="query-presets">
            {snippets.map((s) => (
              <button
                key={s.label}
                onClick={() => {
                  setSql(s.sql);
                  setError("");
                }}
              >
                {s.label}
              </button>
            ))}
          </div>
          <label className="sr-only" htmlFor="sql-editor">
            SQL query
          </label>
          <textarea
            id="sql-editor"
            className="sql-editor"
            value={sql}
            spellCheck={false}
            onChange={(e) => setSql(e.target.value)}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                e.preventDefault();
                void run();
              }
            }}
          />
          <div className="query-actions">
            <span>Read only · Up to 1,000 rows · Ctrl + Enter</span>
            <button
              className="primary-button"
              onClick={() => void run()}
              disabled={running}
            >
              {running ? "Running in browser…" : "Run query"}
              <span aria-hidden="true">{running ? "" : "↗︎"}</span>
            </button>
          </div>
          {error && (
            <div role="alert" className="error-message">
              {error}
            </div>
          )}
        </section>
        <aside className="schema-panel">
          <span className="eyebrow">THE DATA CATALOG</span>
          <h2>Published marts</h2>
          {tables.map((table) => (
            <details key={table.name}>
              <summary>
                <span aria-hidden="true">▦</span>
                <code>{table.name}</code>
              </summary>
              {table.columns?.length ? (
                <ul>
                  {table.columns.map((col) => (
                    <li key={columnName(col)}>
                      <code>{columnName(col)}</code>
                    </li>
                  ))}
                </ul>
              ) : (
                <p>
                  Use the warehouse page to inspect this table’s grain and
                  contract.
                </p>
              )}
              <button
                className="text-button"
                onClick={() => setSql(`SELECT * FROM ${table.name}\nLIMIT 25`)}
              >
                Inspect rows ↗︎
              </button>
            </details>
          ))}
          <p className="caption">
            Every query is parsed and checked against this list before
            execution. External files, writes, and unrecognized functions are
            refused.
          </p>
        </aside>
      </div>
      <Results result={result} />
    </>
  );
}
const defaultQuestions = [
  "Delivered GMV by month",
  "Which states have the highest late rate?",
  "Top 10 categories by delivered GMV",
  "Average review score by state",
];
export function Ask() {
  const { manifest } = useData();
  const [question, setQuestion] = useState("");
  const [sql, setSql] = useState("");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [backend, setBackend] = useState("Browser grammar");
  const [audit, setAudit] = useState<Row[]>([]);
  const api = process.env.NEXT_PUBLIC_API_URL || "";
  const examples = manifest?.assistant?.examples?.length
    ? manifest.assistant.examples.map((e) =>
        typeof e === "string" ? e : e.question,
      )
    : defaultQuestions;
  useEffect(() => {
    if (api)
      fetch(`${api}/audit`, { signal: AbortSignal.timeout(4000) })
        .then((r) => (r.ok ? r.json() : []))
        .then((value) =>
          setAudit(
            Array.isArray(value) ? value : value.rows || value.audit || [],
          ),
        )
        .catch(() => {});
  }, [api]);
  async function ask(value = question) {
    setRunning(true);
    setError("");
    setMessage("");
    setSql("");
    setResult(null);
    setQuestion(value);
    try {
      if (api) {
        try {
          const response = await fetch(`${api}/ask`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question: value }),
            signal: AbortSignal.timeout(10000),
          });
          if (!response.ok) throw Error("API unavailable");
          const answer = await response.json();
          setBackend(answer.backend || "Live API");
          setSql(answer.sql || "");
          setMessage(answer.message || "");
          if (answer.status !== "answered") {
            setError(
              answer.message ||
                "Please be more specific about the measure you want.",
            );
            return;
          }
          setResult({
            rows: answer.rows || [],
            columns: answer.columns || Object.keys(answer.rows?.[0] || {}),
          });
          setAudit((prev) => [
            {
              question: value,
              backend: answer.backend,
              status: answer.status,
              audit_id: answer.audit_id,
            },
            ...prev,
          ]);
          return;
        } catch {
          setMessage(
            "The API is unavailable. This answer runs locally against the same published marts.",
          );
        }
      }
      const grammarResponse = await fetch(asset("/data/grammar.json"));
      if (!grammarResponse.ok)
        throw Error("The governed metric catalog is unavailable.");
      const catalog: GrammarCatalog = await grammarResponse.json();
      const parsed = grammarQuestion(value, catalog);
      setSql(parsed.sql);
      setMessage(parsed.message);
      setBackend("Browser grammar");
      setResult(
        await queryWarehouse(
          parsed.sql,
          manifest?.warehouse?.tables || defaultTables,
        ),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setRunning(false);
    }
  }
  const scorecard = manifest?.assistant?.scorecard || [];
  return (
    <>
      <div className="ask-layout">
        <section className="ask-panel">
          <span className="eyebrow">A QUESTION, WITH ITS WORK SHOWN</span>
          <h2>What would you like to know?</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void ask();
            }}
          >
            <label htmlFor="question">Ask about a marketplace measure</label>
            <textarea
              id="question"
              placeholder="How does delivered GMV vary by state?"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              required
              maxLength={1000}
            />
            <div className="query-actions">
              <span className="status-label">
                <span className="source-dot" />
                {backend}
              </span>
              <button
                className="primary-button"
                disabled={running || !question.trim()}
                type="submit"
              >
                {running ? "Finding the answer…" : "Ask the warehouse"}
                <span aria-hidden="true">↗︎</span>
              </button>
            </div>
          </form>
          <div className="question-examples">
            <span className="eyebrow">START WITH A QUESTION</span>
            {examples.slice(0, 4).map((example) => (
              <button
                disabled={running}
                key={example}
                onClick={() => void ask(example)}
              >
                {example}
                <span aria-hidden="true">↗︎</span>
              </button>
            ))}
          </div>
        </section>
        <section className="answer-sql">
          <span className="eyebrow">THE QUERY BEHIND THE ANSWER</span>
          <h2>Nothing behind the curtain.</h2>
          {sql ? (
            <pre>{sql}</pre>
          ) : (
            <p className="quiet">
              The exact SQL will appear here before the result. The assistant
              can only read published marts.
            </p>
          )}
          {message && <p className="answer-message">{message}</p>}
          {error && (
            <p className="error-message" role="alert">
              {error}
            </p>
          )}
          <p className="caption">
            The deterministic grammar is always available. Unrecognized or
            ambiguous requests are refused. No generated prose is used to
            describe an analytical value.
          </p>
        </section>
      </div>
      <Results result={result} />
      <section className="document-section">
        <div className="section-heading">
          <div>
            <span className="eyebrow">MEASURED, NOT ASSUMED</span>
            <h2>The server grammar’s scorecard</h2>
          </div>
        </div>
        <p>
          Server grammar execution accuracy is measured against held-out
          expected answers. Rejection categories are scored against their
          required refusal.
        </p>
        <p className="caption">
          The browser uses the same emitted metric catalog and finite grammar.
          Its checks are recorded separately in the browser test report.
        </p>
        {Array.isArray(scorecard) && scorecard.length ? (
          <DataGrid rows={scorecard} />
        ) : (
          <p className="no-data">
            The evaluation results have not been included in this bundle.
          </p>
        )}
        <Source />
      </section>
      <section className="document-section">
        <h2>Live API audit trail</h2>
        {audit.length ? (
          <DataGrid rows={audit} />
        ) : (
          <p className="quiet">
            {api
              ? "No live API questions are available in this session."
              : "This build is using the local browser backend. Configure the API URL to use its persisted audit trail."}
          </p>
        )}
        <p className="caption">
          Browser questions remain on this device and are not recorded in the
          API audit log.
        </p>
      </section>
    </>
  );
}
