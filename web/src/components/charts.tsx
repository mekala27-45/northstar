"use client";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import {
  format,
  humanize,
  type ChartSpec,
  type Row,
  type Unit,
} from "@/lib/types";
import { Source } from "./shell";

export function DataGrid({
  rows,
  columns,
  title,
}: {
  rows: Row[];
  columns?: string[];
  title?: string;
}) {
  const [sort, setSort] = useState<{ key: string; asc: boolean } | null>(null);
  const [page, setPage] = useState(0);
  const keys = columns?.length ? columns : Object.keys(rows[0] || {});
  const ordered = useMemo(
    () =>
      sort
        ? [...rows].sort((a, b) => {
            const x = a[sort.key],
              y = b[sort.key];
            return (
              (typeof x === "number" && typeof y === "number"
                ? x - y
                : String(x ?? "").localeCompare(String(y ?? ""))) *
              (sort.asc ? 1 : -1)
            );
          })
        : rows,
    [rows, sort],
  );
  if (!keys.length) return <p className="no-data">No rows returned.</p>;
  return (
    <div className="data-grid-wrapper">
      {title && <h3>{title}</h3>}
      <div
        className="table-scroll"
        tabIndex={0}
        role="region"
        aria-label={title || "Data table"}
      >
        <table>
          <thead>
            <tr>
              {keys.map((key) => (
                <th
                  key={key}
                  scope="col"
                  aria-sort={
                    sort?.key === key
                      ? sort.asc
                        ? "ascending"
                        : "descending"
                      : "none"
                  }
                >
                  <button
                    onClick={() => {
                      setSort({
                        key,
                        asc: sort?.key === key ? !sort.asc : true,
                      });
                      setPage(0);
                    }}
                  >
                    {humanize(key)}{" "}
                    <span aria-hidden="true">
                      {sort?.key === key ? (sort.asc ? "↑" : "↓") : "↕"}
                    </span>
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ordered.slice(page * 25, (page + 1) * 25).map((row, index) => (
              <tr key={index}>
                {keys.map((key) => (
                  <td
                    key={key}
                    className={typeof row[key] === "number" ? "numeric" : ""}
                  >
                    {format(row[key])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > 25 && (
        <div className="pagination">
          <span>
            {page * 25 + 1} to {Math.min((page + 1) * 25, rows.length)} of{" "}
            {rows.length} rows
          </span>
          <button disabled={page === 0} onClick={() => setPage(page - 1)}>
            Previous
          </button>
          <button
            disabled={(page + 1) * 25 >= rows.length}
            onClick={() => setPage(page + 1)}
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
function label(value: unknown) {
  if (typeof value === "number") return format(value, "number", true);
  const raw = String(value ?? "");
  if (/^\d{4}-\d{2}/.test(raw)) {
    const date = new Date(raw);
    if (!Number.isNaN(date.valueOf()))
      return date.toLocaleDateString("en-US", {
        month: "short",
        year: "2-digit",
        timeZone: "UTC",
      });
  }
  return raw.length > 16 ? raw.slice(0, 14) + "…" : raw.replaceAll("_", " ");
}
const numeric = (value: unknown) =>
  typeof value === "number" && Number.isFinite(value);
export function ChartCard({
  chart,
  featured = false,
}: {
  chart: ChartSpec;
  featured?: boolean;
}) {
  const [table, setTable] = useState(false);
  const [tip, setTip] = useState<string>("");
  const svgRef = useRef<SVGSVGElement>(null);
  const [pixelScale, setPixelScale] = useState(1);
  useEffect(() => {
    const element = svgRef.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => {
      setPixelScale(Math.max(0.2, entry.contentRect.width / 760));
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [table]);
  const id = useId().replaceAll(":", "");
  const { data, series } = chart;
  const width = 760,
    height = featured ? 286 : 300,
    left = 70,
    right = 30,
    top = 25,
    bottom = 55,
    plotWidth = width - left - right,
    plotHeight = height - top - bottom;
  const values = data.flatMap((row) =>
    series.map((s) => row[s.key]).filter(numeric),
  ) as number[];
  const rawMin = Math.min(0, ...values),
    rawMax = Math.max(0, ...values);
  const range = rawMax - rawMin || 1;
  const min = rawMin < 0 ? rawMin - range * 0.07 : 0,
    max = rawMax + range * 0.12;
  const y = (value: number) =>
    top + plotHeight - ((value - min) / (max - min)) * plotHeight;
  const numericX =
    chart.type !== "bar" &&
    chart.type !== "heatmap" &&
    data.every((row) => numeric(row[chart.x]));
  const xValues = numericX ? data.map((row) => Number(row[chart.x])) : [];
  const xMin = numericX ? Math.min(...xValues) : 0;
  const xRange = numericX ? Math.max(...xValues) - xMin || 1 : 1;
  const x = (i: number) =>
    left +
    (numericX
      ? (Number(data[i][chart.x]) - xMin) / xRange
      : chart.type === "bar"
        ? (i + 0.5) / Math.max(data.length, 1)
        : i / Math.max(data.length - 1, 1)) *
      plotWidth;
  const ticks = Array.from(
    { length: 5 },
    (_, i) => min + ((max - min) * i) / 4,
  );
  const tickIndices = [
    ...new Set(
      Array.from({ length: Math.min(6, data.length) }, (_, i) =>
        Math.round(
          (i * (data.length - 1)) / Math.max(1, Math.min(6, data.length) - 1),
        ),
      ),
    ),
  ];
  const tooltip = (row: Row, s: (typeof series)[number]) =>
    `${row[chart.x]} · ${s.label}: ${format(row[s.key], chart.unit)}`;
  const markProps = (row: Row, s: (typeof series)[number]) => ({
    tabIndex: 0,
    "aria-label": tooltip(row, s),
    "data-series": s.key,
    onMouseEnter: () => setTip(tooltip(row, s)),
    onMouseLeave: () => setTip(""),
    onFocus: () => setTip(tooltip(row, s)),
    onBlur: () => setTip(""),
  });
  return (
    <section
      className={`chart-card ${featured ? "featured-chart" : ""}`}
      data-chart={chart.id}
    >
      <div className="chart-heading">
        <div>
          <span className="eyebrow">
            {featured ? "THE NORTH STAR" : "THE EVIDENCE"}
          </span>
          <h2>{chart.title}</h2>
        </div>
        <div
          className="view-toggle"
          role="group"
          aria-label={`View for ${chart.title}`}
        >
          <button
            aria-pressed={!table}
            onClick={() => setTable(false)}
            title="Show chart"
          >
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M2 13V9m6 4V3m6 10V6" />
            </svg>
            <span>Chart</span>
          </button>
          <button
            aria-pressed={table}
            onClick={() => setTable(true)}
            title="Show table"
          >
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M2 3h12v10H2zm0 3h12M2 9h12M6 3v10" />
            </svg>
            <span>Table</span>
          </button>
        </div>
      </div>
      <div className="chart-legend">
        {chart.type === "heatmap" ? (
          <>
            <span>Lower observed share</span>
            <span className="heatmap-scale">
              {Array.from({ length: 9 }, (_, i) => (
                <i key={i} style={{ background: `var(--seq-${i})` }} />
              ))}
            </span>
            <span>Higher observed share</span>
          </>
        ) : (
          series.map((s, index) => (
            <span key={s.key} data-legend-series={s.key}>
              <i
                style={{ background: `var(--series-${index % 8})` }}
                className={`legend-mark pattern-${index % 3}`}
              />
              {s.label}
            </span>
          ))
        )}
      </div>
      {table ? (
        <DataGrid
          rows={data}
          columns={[
            chart.x,
            ...series.map((s) => s.key),
            ...(chart.censored_key ? [chart.censored_key] : []),
          ]}
        />
      ) : data.length && values.length ? (
        <div className="svg-wrapper">
          <svg
            ref={svgRef}
            className="chart-svg"
            role="img"
            aria-label={chart.title}
            viewBox={`0 0 ${width} ${height}`}
          >
            <title>{chart.title}</title>
            <desc>{chart.callout}</desc>
            <defs>
              <pattern
                id={`censored-${id}`}
                width="7"
                height="7"
                patternUnits="userSpaceOnUse"
                patternTransform="rotate(45)"
              >
                <line
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="7"
                  stroke="var(--rule)"
                  strokeWidth="2"
                />
              </pattern>
            </defs>
            {chart.type !== "heatmap" &&
              ticks.map((value, i) => (
                <g key={i}>
                  <line
                    x1={left}
                    x2={width - right}
                    y1={y(value)}
                    y2={y(value)}
                    className="gridline"
                  />
                  <text
                    x={left - 13}
                    y={y(value) + 4}
                    textAnchor="end"
                    className="axis-label"
                  >
                    {format(value, chart.unit, true)}
                  </text>
                </g>
              ))}
            {chart.censored_key &&
              data.map((row, i) =>
                row[chart.censored_key!] === true ? (
                  <rect
                    key={i}
                    x={Math.max(left, x(i) - plotWidth / data.length / 2)}
                    y={top}
                    width={plotWidth / data.length}
                    height={plotHeight}
                    fill={`url(#censored-${id})`}
                  >
                    <title>
                      Censored observation: delivery window incomplete
                    </title>
                  </rect>
                ) : null,
              )}
            {chart.type === "heatmap"
              ? series.map((s, si) =>
                  data.map((row, i) => {
                    const value = row[s.key];
                    const level =
                      typeof value === "number"
                        ? Math.max(
                            0,
                            Math.min(
                              8,
                              Math.floor(
                                ((value - Math.min(...values)) /
                                  (Math.max(...values) - Math.min(...values) ||
                                    1)) *
                                  8,
                              ),
                            ),
                          )
                        : -1;
                    return (
                      <g key={`${s.key}-${i}`}>
                        <rect
                          {...markProps(row, s)}
                          x={left + (i * plotWidth) / data.length + 1}
                          y={top + (si * plotHeight) / series.length + 1}
                          width={Math.max(1, plotWidth / data.length - 2)}
                          height={plotHeight / series.length - 2}
                          rx="2"
                          fill={
                            level < 0
                              ? `url(#censored-${id})`
                              : `var(--seq-${level})`
                          }
                        >
                          <title>{tooltip(row, s)}</title>
                        </rect>
                        {i === 0 && (
                          <text
                            x={left - 10}
                            y={
                              top +
                              ((si + 0.5) * plotHeight) / series.length +
                              4
                            }
                            className="axis-label"
                            textAnchor="end"
                          >
                            {label(s.label)}
                          </text>
                        )}
                      </g>
                    );
                  }),
                )
              : series.map((s, si) => {
                  const valid = data
                    .map((row, i) => ({ row, i, v: row[s.key] }))
                    .filter((d) => numeric(d.v)) as {
                    row: Row;
                    i: number;
                    v: number;
                  }[];
                  const stroke = `var(--series-${si % 8})`;
                  const d = data
                    .map((row, i) =>
                      numeric(row[s.key])
                        ? `${i === 0 || !numeric(data[i - 1]?.[s.key]) ? "M" : "L"}${x(i)},${y(row[s.key] as number)}`
                        : "",
                    )
                    .join(" ");
                  return (
                    <g key={s.key}>
                      {(chart.type === "line" || chart.type === "area") && (
                        <>
                          {chart.type === "area" && valid.length > 1 && (
                            <path
                              d={`${d} L${x(valid.at(-1)!.i)},${y(0)} L${x(valid[0].i)},${y(0)} Z`}
                              fill={stroke}
                              fillOpacity=".08"
                            />
                          )}
                          <path
                            d={d}
                            fill="none"
                            stroke={stroke}
                            strokeWidth="2"
                            vectorEffect="non-scaling-stroke"
                            strokeDasharray={
                              si === 0
                                ? undefined
                                : si % 2 === 1
                                  ? "6 4"
                                  : "2 4"
                            }
                            strokeLinecap="round"
                          />
                        </>
                      )}
                      {valid.map(({ row, i, v }) =>
                        chart.type === "bar" ? (
                          <rect
                            key={i}
                            {...markProps(row, s)}
                            x={
                              x(i) -
                              (plotWidth / data.length) * 0.37 +
                              si *
                                (((plotWidth / data.length) * 0.74) /
                                  series.length)
                            }
                            y={Math.min(y(v), y(0))}
                            width={Math.max(
                              2 / pixelScale,
                              ((plotWidth / data.length) * 0.74) /
                                series.length -
                                2 / pixelScale,
                            )}
                            height={Math.max(
                              2 / pixelScale,
                              Math.abs(y(v) - y(0)),
                            )}
                            rx={4 / pixelScale}
                            fill={stroke}
                          >
                            <title>{tooltip(row, s)}</title>
                          </rect>
                        ) : (
                          <circle
                            key={i}
                            {...markProps(row, s)}
                            cx={x(i)}
                            cy={y(v)}
                            r={(chart.type === "scatter" ? 5 : 4) / pixelScale}
                            fill={si % 2 === 0 ? stroke : "var(--paper)"}
                            stroke={stroke}
                            strokeWidth="2"
                            vectorEffect="non-scaling-stroke"
                          >
                            <title>{tooltip(row, s)}</title>
                          </circle>
                        ),
                      )}
                      {(chart.type === "line" || chart.type === "area") &&
                        series.length <= 4 &&
                        valid.length > 0 && (
                          <text
                            x={x(valid.at(-1)!.i) - 7}
                            y={Math.max(top + 11, y(valid.at(-1)!.v) - 12)}
                            textAnchor="end"
                            className="direct-label"
                          >
                            {s.label}
                          </text>
                        )}
                    </g>
                  );
                })}
            {tickIndices.map((i) => (
              <text
                key={i}
                x={x(i)}
                y={height - 20}
                textAnchor={
                  i === 0 ? "start" : i === data.length - 1 ? "end" : "middle"
                }
                className="axis-label"
              >
                {numericX && /rate|share|probability/i.test(chart.x)
                  ? format(data[i][chart.x], "percent")
                  : label(data[i][chart.x])}
              </text>
            ))}
          </svg>
          <div
            className={`chart-tooltip ${tip ? "visible" : ""}`}
            role="status"
          >
            {tip || "Hover or focus a mark for the exact value"}
          </div>
        </div>
      ) : (
        <p className="no-data">No eligible observations for this measure.</p>
      )}
      <p className="chart-callout">
        <span aria-hidden="true">↳</span>
        {chart.callout}
      </p>
      <div className="chart-foot">
        <Source small />
        <details className="query-details">
          <summary>View SQL</summary>
          <pre>{chart.query}</pre>
        </details>
      </div>
    </section>
  );
}

export function MiniSpark({ chart }: { chart?: ChartSpec }) {
  if (!chart?.data.length) return null;
  const series = chart.series[0];
  const values = chart.data.map((row) =>
    numeric(row[series.key]) ? Number(row[series.key]) : null,
  );
  const observed = values.filter((value) => value !== null) as number[];
  if (!observed.length) return null;
  const min = Math.min(...observed),
    range = Math.max(...observed) - min || 1;
  return (
    <svg
      className="mini-spark"
      viewBox="0 0 110 38"
      aria-label={`${series.label} trend`}
    >
      <path
        d={values
          .map((v, i) =>
            v === null
              ? ""
              : `${i && values[i - 1] !== null ? "L" : "M"}${3 + (i * 104) / Math.max(values.length - 1, 1)},${34 - ((v - min) / range) * 30}`,
          )
          .join(" ")}
        fill="none"
        stroke="var(--series-0)"
        strokeWidth="2"
      />
    </svg>
  );
}
