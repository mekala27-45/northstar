"use client";
import Link from "next/link";
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import {
  asset,
  columnName,
  format,
  humanize,
  type ChartSpec,
  type Question,
  type Row,
} from "@/lib/types";
import { ChartCard, DataGrid, MiniSpark } from "./charts";
const Ask = dynamic(() => import("./workspace").then((module) => module.Ask));
const Explore = dynamic(() =>
  import("./workspace").then((module) => module.Explore),
);
import { WeekAtlas } from "./week-atlas";
import { StateMap } from "./state-map";
import { dateLabel, Loading, Source, sourceName, useData } from "./shell";
const pageTitles: Record<
  string,
  { label: string; title: string; answer: string }
> = {
  ask: {
    label: "THE ANALYST’S WORKSPACE",
    title: "Can I ask my own question?",
    answer: "Ask in plain English. Read the SQL. Inspect the answer.",
  },
  explore: {
    label: "THE ANALYST’S WORKSPACE",
    title: "Follow your own line of inquiry.",
    answer:
      "An open SQL workspace over the same governed data behind every chart.",
  },
  notebooks: {
    label: "THE WORK BEHIND THE ANSWER",
    title: "The analyst’s notebooks.",
    answer:
      "Executed analyses, the choices that held up, and the approaches that did not.",
  },
  warehouse: {
    label: "FROM SOURCE TO METRIC",
    title: "A foundation you can inspect.",
    answer:
      "The grain, lineage, and contracts behind the marketplace question book.",
  },
  report: {
    label: "THE EXECUTIVE MEMO",
    title: "What should we do?",
    answer: "The evidence, a recommendation, and what would change our mind.",
  },
};

export function Dashboard({ slug }: { slug: string }) {
  const { manifest } = useData();
  if (!manifest) return <Loading />;
  const question = manifest.questions[slug];
  const fallback = pageTitles[slug];
  const overview = slug === "business";
  const title = question?.title || fallback?.title || humanize(slug);
  const answer =
    question?.answer ||
    fallback?.answer ||
    "The published warehouse provides the evidence for this question.";
  return (
    <div className={`page-content ${overview ? "overview-page" : ""}`}>
      <div className="page-kicker">
        <span className="eyebrow">
          {overview
            ? "THE EXECUTIVE OVERVIEW"
            : fallback?.label ||
              `THE QUESTION BOOK · ${String(question?.id || slug).replace(/^q/i, "")}`}
        </span>
        <span className="data-tag">
          <span className="source-dot" />
          {sourceName(manifest.metadata.backend)}
        </span>
      </div>
      <header className="page-heading">
        <h1>{title}</h1>
        <p className="page-answer">{answer}</p>
      </header>
      {overview ? (
        <Overview question={question} />
      ) : slug === "ask" ? (
        <Ask />
      ) : slug === "explore" ? (
        <Explore />
      ) : slug === "notebooks" ? (
        <Notebooks />
      ) : slug === "warehouse" ? (
        <Warehouse />
      ) : slug === "report" ? (
        <Report question={question} />
      ) : slug === "quality" ? (
        <Quality question={question} />
      ) : question ? (
        <QuestionPage question={question} slug={slug} />
      ) : (
        <p className="no-data">
          This question has not been included in the pipeline bundle.
        </p>
      )}
    </div>
  );
}
function Overview({ question }: { question: Question }) {
  const { manifest } = useData();
  if (!manifest) return null;
  const kpis = manifest.kpis || [];
  const northStar =
    kpis.find((k) => /delivered_gmv|north_star/.test(k.key)) || kpis[0];
  const supporting = kpis.filter((k) => k !== northStar).slice(0, 3);
  const charts = question?.charts || [];
  const insights = (manifest.insights || []).slice(0, 3);
  return (
    <>
      <section className="kpi-strip" aria-label="Key performance indicators">
        <div className="north-star-kpi">
          <span className="eyebrow">
            <span className="little-star" aria-hidden="true">
              ✳︎
            </span>{" "}
            THE NORTH STAR
          </span>
          <h2>{northStar?.label || "Delivered GMV"}</h2>
          <div className="hero-number">
            {northStar
              ? format(northStar.value, northStar.unit, true)
              : "Not available"}
          </div>
          <p>{northStar?.detail || "Mature, delivered order value."}</p>
          <MiniSpark chart={charts[0]} />
        </div>
        {supporting.map((kpi) => (
          <div className="supporting-kpi" key={kpi.key}>
            <h2>{kpi.label}</h2>
            <strong>{format(kpi.value, kpi.unit, true)}</strong>
            <p>{kpi.detail}</p>
            <Link
              href={
                /review/.test(kpi.key)
                  ? "/experience/"
                  : /late|time|deliver/.test(kpi.key)
                    ? "/logistics/"
                    : "/growth/"
              }
            >
              Explore measure <span aria-hidden="true">↗︎</span>
            </Link>
          </div>
        ))}
      </section>
      {charts[0]?.x === "week" && <WeekAtlas chart={charts[0]} />}
      <div className="overview-evidence">
        <div>{charts[0] && <ChartCard chart={charts[0]} featured />}</div>
        <aside className="decision-desk">
          <div className="section-heading">
            <span className="eyebrow">THE DECISION DESK</span>
            <span className="edition-mark" aria-hidden="true">
              ↗︎
            </span>
          </div>
          <h2>
            What deserves
            <br />
            your attention.
          </h2>
          {insights.map((insight, index) => (
            <article key={insight.title}>
              <span className="insight-number">0{index + 1}</span>
              <div>
                <Link
                  href={`/${insight.slug === "business" ? "" : insight.slug + "/"}`}
                >
                  <h3>
                    {insight.title}
                    <span aria-hidden="true"> ↗︎</span>
                  </h3>
                </Link>
                <p>{insight.text}</p>
              </div>
            </article>
          ))}
          <Link className="desk-footer" href="/report/">
            Read the executive recommendation <span aria-hidden="true">↗︎</span>
          </Link>
        </aside>
      </div>
      {question?.metrics &&
        typeof question.metrics.delivered_gmv === "number" && (
          <section className="kpi-tree">
            <div className="section-heading">
              <div>
                <span className="eyebrow">THE KPI TREE</span>
                <h2>What makes the north star move?</h2>
              </div>
              <span className="quiet">Across mature purchase cohorts</span>
            </div>
            {[
              [
                {
                  key: "delivered_orders",
                  label: "Delivered orders",
                  unit: "number",
                },
                {
                  key: "average_order_value",
                  label: "Average order value",
                  unit: "BRL",
                },
                { key: "delivered_gmv", label: "Delivered GMV", unit: "BRL" },
              ],
              [
                {
                  key: "delivered_customers",
                  label: "Delivered customers",
                  unit: "number",
                },
                {
                  key: "orders_per_customer",
                  label: "Orders per customer",
                  unit: "number",
                },
                {
                  key: "delivered_orders",
                  label: "Delivered orders",
                  unit: "number",
                },
              ],
            ].map((equation, equationIndex) => (
              <div className="kpi-equation" key={equationIndex}>
                {equation.map((metric, index) => (
                  <div className="equation-term" key={metric.key}>
                    {index > 0 && (
                      <span className="equation-operator" aria-hidden="true">
                        {index === 2 ? "=" : "×"}
                      </span>
                    )}
                    <div>
                      <span>{metric.label}</span>
                      <strong>
                        {format(
                          question.metrics?.[metric.key] as number,
                          metric.unit,
                          metric.key !== "orders_per_customer",
                        )}
                      </strong>
                    </div>
                  </div>
                ))}
              </div>
            ))}
            <Source small />
          </section>
        )}
      <section className="analyst-note">
        <span className="eyebrow">A NOTE FROM THE ANALYST</span>
        <div>
          <h2>The tail needs two separate checks.</h2>
          <p>
            Two boundaries affect the tail: some orders lack enough follow-up to
            observe delivery, while other weeks lack consistent source coverage.
            Neither should be presented as evidence of a business collapse.
          </p>
          <Link href="/quality/">Inspect the observation rules ↗︎</Link>
        </div>
        <span className="note-symbol" aria-hidden="true">
          *
        </span>
      </section>
      {charts.length > 1 && (
        <div className="chart-grid">
          {charts.slice(1).map((chart) => (
            <ChartCard chart={chart} key={chart.id} />
          ))}
        </div>
      )}
      <section className="question-directory">
        <div className="section-heading">
          <div>
            <span className="eyebrow">THE QUESTION BOOK</span>
            <h2>A business is more than one number.</h2>
          </div>
          <Link href="/explore/" className="text-button">
            Go to the warehouse ↗︎
          </Link>
        </div>
        <div className="directory-grid">
          {Object.entries(manifest.questions)
            .filter(
              ([key]) =>
                !["business", "ask", "quality", "report"].includes(key),
            )
            .map(([key, q], index) => (
              <Link href={`/${key}/`} key={key}>
                <span className="eyebrow">
                  {String(index + 2).padStart(2, "0")} / {humanize(key)}
                </span>
                <h3>{q.title}</h3>
                <span className="directory-arrow" aria-hidden="true">
                  ↗︎
                </span>
              </Link>
            ))}
        </div>
      </section>
      <Method question={question} />
    </>
  );
}
function QuestionPage({
  question,
  slug,
}: {
  question: Question;
  slug: string;
}) {
  const [uplift, setUplift] = useState(0);
  const transform = (chart: ChartSpec): ChartSpec => {
    if (!uplift || slug !== "forecast") return chart;
    const predicted = chart.series.filter((s) =>
      /forecast|predict|lower|upper|interval/i.test(s.key + " " + s.label),
    );
    if (!predicted.length) return chart;
    return {
      ...chart,
      title: `${chart.title}: planning assumption`,
      data: chart.data.map((row) =>
        Object.fromEntries(
          Object.entries(row).map(([key, value]) => [
            key,
            predicted.some((s) => s.key === key) && typeof value === "number"
              ? value * (1 + uplift / 100)
              : value,
          ]),
        ),
      ),
      callout: `Planning scenario: scale the published forecast and its interval by ${uplift}% without refitting the model. ${chart.callout}`,
    };
  };
  return (
    <>
      {slug === "logistics" && question.metrics?.promoted === false && (
        <section className="model-status">
          <span className="status-symbol" aria-hidden="true">
            !
          </span>
          <div>
            <span className="eyebrow">PROMOTION DECISION</span>
            <h2>Research candidate. Not promoted.</h2>
            <p>
              The candidate has not cleared every required gate. Keep the
              baseline in the decision process and inspect the held-out
              scorecard before acting on individual predictions.
            </p>
            <details>
              <summary>Inspect promotion gates</summary>
              <DataGrid
                rows={(question.metrics.promotion_gates || []) as Row[]}
              />
            </details>
          </div>
        </section>
      )}
      {slug === "forecast" &&
        typeof question.metrics?.interval_coverage === "number" &&
        typeof question.metrics?.nominal_coverage === "number" &&
        question.metrics.interval_coverage <
          question.metrics.nominal_coverage && (
          <section className="model-status">
            <span className="status-symbol" aria-hidden="true">
              !
            </span>
            <div>
              <span className="eyebrow">READ THE INTERVAL WITH CARE</span>
              <h2>The uncertainty band is undercalibrated.</h2>
              <p>
                Measured coverage is{" "}
                {format(question.metrics.interval_coverage, "percent")} against
                a nominal target of{" "}
                {format(question.metrics.nominal_coverage, "percent")}. Use the
                forecast for scenario planning; the published band understates
                observed uncertainty.
              </p>
            </div>
          </section>
        )}
      {slug === "logistics" &&
        question.charts.find((chart) => chart.x === "customer_state") && (
          <StateMap
            chart={question.charts.find(
              (chart) => chart.x === "customer_state",
            )!}
          />
        )}
      {slug === "forecast" && (
        <section className="scenario-panel">
          <div>
            <span className="eyebrow">PLANNING DESK</span>
            <h2>What if demand changes?</h2>
            <p>
              Apply a uniform demand assumption to the forecast and interval.
              The backtest stays fixed.
            </p>
          </div>
          <div>
            <label htmlFor="uplift">
              Demand adjustment{" "}
              <strong>
                {uplift > 0 ? "+" : ""}
                {uplift}%
              </strong>
            </label>
            <input
              id="uplift"
              type="range"
              min="-30"
              max="30"
              step="1"
              value={uplift}
              onChange={(e) => setUplift(Number(e.target.value))}
            />
            <div className="range-labels">
              <span>Lower demand</span>
              <button className="text-button" onClick={() => setUplift(0)}>
                Reset assumption
              </button>
              <span>Higher demand</span>
            </div>
          </div>
        </section>
      )}
      <div className="question-charts">
        {(question.charts || []).map((chart, index) => (
          <ChartCard
            key={chart.id}
            chart={transform(chart)}
            featured={index === 0}
          />
        ))}
      </div>
      {question.tables?.map((table) => (
        <section className="document-section" key={table.title}>
          <h2>{table.title}</h2>
          <DataGrid rows={table.rows} columns={table.columns} />
          <Source />
        </section>
      ))}
      <Method question={question} />
    </>
  );
}
function Method({ question }: { question?: Question }) {
  if (!question) return null;
  return (
    <section className="method-block">
      <div>
        <span className="eyebrow">METHOD & LIMITATIONS</span>
        <h2>How to read this answer.</h2>
      </div>
      <div>
        <h3>The method</h3>
        <p>{question.method}</p>
        {question.north_star_link && (
          <p className="caption">
            North star connection: {question.north_star_link}
          </p>
        )}
        <h3>What the data cannot tell us</h3>
        <ul>
          {(question.limitations || []).map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
        <details>
          <summary>Inspect the source query</summary>
          <pre>{question.query}</pre>
        </details>
        <Link href="/notebooks/">Read the analysis notebooks ↗︎</Link>
      </div>
    </section>
  );
}
function Quality({ question }: { question?: Question }) {
  const { manifest } = useData();
  if (!manifest) return null;
  const q = manifest.quality;
  return (
    <>
      <div className="quality-score">
        <span
          className={`quality-icon ${q.dbt.failed ? "is-warning" : ""}`}
          aria-hidden="true"
        >
          {q.dbt.failed ? "!" : "✓"}
        </span>
        <div>
          <span className="eyebrow">WAREHOUSE CONTRACTS</span>
          <h2>{format(q.dbt.passed)} checks passed</h2>
          <p>
            {q.dbt.failed
              ? `${format(q.dbt.failed)} checks need attention.`
              : "The published dbt checks passed."}{" "}
            {format(q.dbt.total)} checks in the recorded run.
          </p>
        </div>
        <Link href="/warehouse/">Inspect the warehouse ↗︎</Link>
      </div>
      {question?.charts?.map((chart) => (
        <ChartCard chart={chart} key={chart.id} />
      ))}
      {[
        {
          title: "Quarantined records",
          text: "Defective records are isolated by a named rule. A quarantined row is not silently counted in a business measure.",
          rows: q.quarantine,
        },
        {
          title: "The same measure, at every grain",
          text: "Reconciliation compares governed measures after aggregation. Differences remain visible here.",
          rows: q.reconciliation,
        },
        {
          title: "The observation calendar",
          text: "Maturity rules distinguish incomplete follow-up from a measured business outcome.",
          rows: q.censoring,
        },
      ].map((section) => (
        <section className="document-section" key={section.title}>
          <h2>{section.title}</h2>
          <p>{section.text}</p>
          <DataGrid rows={section.rows || []} />
          <Source />
        </section>
      ))}
      <section className="provenance-panel">
        <span className="eyebrow">PROVENANCE & LICENSE</span>
        <h2>Know the source before the result.</h2>
        <dl>
          <div>
            <dt>Source backend</dt>
            <dd>{sourceName(manifest.metadata.backend)}</dd>
          </div>
          <div>
            <dt>Snapshot date</dt>
            <dd>{dateLabel(manifest.metadata.as_of)}</dd>
          </div>
          <div>
            <dt>Source orders</dt>
            <dd>{format(manifest.metadata.order_count)}</dd>
          </div>
          <div>
            <dt>Data license</dt>
            <dd>CC BY-NC-SA 4.0 · Olist</dd>
          </div>
          <div>
            <dt>Code license</dt>
            <dd>Apache 2.0</dd>
          </div>
          <div>
            <dt>Artifact fingerprint</dt>
            <dd className="hash">
              {manifest.metadata.data_hash || "See pipeline manifest"}
            </dd>
          </div>
        </dl>
        <a
          href="https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
          target="_blank"
          rel="noreferrer"
        >
          Original dataset ↗︎
        </a>
      </section>
      <Method question={question} />
    </>
  );
}
function DocumentFrame({ file, title }: { file: string; title: string }) {
  const [available, setAvailable] = useState<boolean | null>(null);
  const [height, setHeight] = useState(1100);
  useEffect(() => {
    setAvailable(null);
    fetch(asset(file), { method: "HEAD" })
      .then((r) => setAvailable(r.ok))
      .catch(() => setAvailable(false));
  }, [file]);
  return available === false ? (
    <div className="no-data">
      This document has not been published in the current bundle. Run the
      documentation export step to generate it.
    </div>
  ) : available === null ? (
    <div className="skeleton skeleton-chart" />
  ) : (
    <iframe
      title={title}
      className="document-frame"
      src={asset(file)}
      style={{ height }}
      onLoad={(e) => {
        const body = e.currentTarget.contentDocument?.body;
        if (body) setHeight(Math.max(700, body.scrollHeight + 50));
      }}
    />
  );
}
function Notebooks() {
  const { manifest } = useData();
  const notebooks = manifest?.notebooks || [
    {
      title: "Exploratory analysis",
      file: "/notebooks/01_eda.html",
      description:
        "The source data, its defects, and the first business questions.",
    },
    {
      title: "Reviews and text",
      file: "/notebooks/02_reviews.html",
      description:
        "Customer feedback, an evaluated text baseline, and its limits.",
    },
    {
      title: "Forecast selection",
      file: "/notebooks/03_forecast_selection.html",
      description:
        "Rolling origins, honest baselines, and a held-out comparison.",
    },
    {
      title: "Late delivery model",
      file: "/notebooks/04_late_delivery_model.html",
      description:
        "Point-in-time features, calibration, and the promotion decision.",
    },
  ];
  const [selected, setSelected] = useState(0);
  return (
    <>
      <div
        className="notebook-tabs"
        role="tablist"
        aria-label="Analysis notebooks"
      >
        {notebooks.map((notebook, index) => (
          <button
            key={notebook.file}
            role="tab"
            aria-selected={selected === index}
            onClick={() => setSelected(index)}
          >
            <span className="eyebrow">
              NOTEBOOK {String(index + 1).padStart(2, "0")}
            </span>
            <strong>{notebook.title}</strong>
            <span>{notebook.description}</span>
            <span className="tab-arrow" aria-hidden="true">
              ↗︎
            </span>
          </button>
        ))}
      </div>
      <section className="notebook-document">
        <div className="section-heading">
          <h2>{notebooks[selected]?.title}</h2>
          <a
            href={asset(notebooks[selected]?.file || "")}
            target="_blank"
            rel="noreferrer"
          >
            Open document ↗︎
          </a>
        </div>
        <DocumentFrame
          title={notebooks[selected]?.title || "Notebook"}
          file={notebooks[selected]?.file || ""}
        />
      </section>
    </>
  );
}
function Warehouse() {
  const { manifest } = useData();
  const tables = manifest?.warehouse?.tables || [];
  return (
    <>
      <div className="lineage">
        <div>
          <span className="eyebrow">SOURCE</span>
          <strong>Olist relational tables</strong>
          <p>Orders, items, payments, reviews, products, customers, sellers.</p>
        </div>
        <span aria-hidden="true">→</span>
        <div>
          <span className="eyebrow">CONTRACTS</span>
          <strong>Stage & quarantine</strong>
          <p>Typed schemas, named defect rules, and an observation calendar.</p>
        </div>
        <span aria-hidden="true">→</span>
        <div>
          <span className="eyebrow">WAREHOUSE</span>
          <strong>Star schema marts</strong>
          <p>
            Order grain preserved. One governed definition per business measure.
          </p>
        </div>
        <span aria-hidden="true">→</span>
        <div>
          <span className="eyebrow">DECISION</span>
          <strong>The question book</strong>
          <p>Tested analysis, traced charts, and a rendered recommendation.</p>
        </div>
      </div>
      <div className="warehouse-intro">
        <h2>One order means one order.</h2>
        <p>
          Order items, payments, and reviews are aggregated before joining the
          order fact. The governed metric view applies the maturity calendar
          once so delivery metrics can be reconciled across dates, states,
          sellers, and categories.
        </p>
        <Link href="/explore/" className="primary-button">
          Query the warehouse ↗︎
        </Link>
      </div>
      <div className="warehouse-tables">
        {tables.map((table) => (
          <section key={table.name}>
            <div className="section-heading">
              <h3>
                <code>{table.name}</code>
              </h3>
              <a
                href={asset(`/data/${table.file || table.name + ".parquet"}`)}
                download
              >
                Parquet ↓
              </a>
            </div>
            <p>
              {/metric/.test(table.name)
                ? "Governed business measures with the observation rules applied."
                : /fact_order_items/.test(table.name)
                  ? "One row per order item. Join after aggregation to preserve order grain."
                  : /fact_orders/.test(table.name)
                    ? "One row per order, with payment and item values already aggregated."
                    : "Published warehouse mart. Column definitions are recorded by the pipeline."}
            </p>
            <div className="schema-chips">
              {table.columns?.map((col) => (
                <code
                  key={columnName(col)}
                  title={typeof col === "string" ? undefined : col.type}
                >
                  {columnName(col)}
                </code>
              ))}
            </div>
          </section>
        ))}
      </div>
      <section className="document-section">
        <h2>Warehouse documentation</h2>
        <DocumentFrame
          title="dbt warehouse documentation"
          file="/warehouse-docs/index.html"
        />
      </section>
      <Source />
    </>
  );
}
function Report({ question }: { question?: Question }) {
  return (
    <>
      <div className="report-toolbar">
        <span>Prepared for the Chief Executive</span>
        <a href={asset("/report/memo.html")} target="_blank" rel="noreferrer">
          Open printable memo ↗︎
        </a>
        <a
          href={asset("/exports/northstar-executive.xlsx")}
          download
          className="primary-button"
        >
          Executive workbook ↓
        </a>
      </div>
      <DocumentFrame title="Executive memo" file="/report/memo.html" />
      {question && <Method question={question} />}
    </>
  );
}
