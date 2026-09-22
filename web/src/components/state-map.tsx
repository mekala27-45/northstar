"use client";

import { useEffect, useState } from "react";
import { asset, format, type ChartSpec } from "@/lib/types";
import { DataGrid } from "./charts";
import { Source } from "./shell";

type Point = [number, number];
interface Feature {
  properties: { uf: string; name: string };
  geometry: {
    type: "Polygon" | "MultiPolygon";
    coordinates: Point[][] | Point[][][];
  };
}
interface Geography {
  features: Feature[];
}
const project = ([lon, lat]: Point): Point => [
  25 + (lon + 75) * 11,
  25 + (6 - lat) * 11,
];
function rings(feature: Feature): Point[][] {
  return feature.geometry.type === "Polygon"
    ? (feature.geometry.coordinates as Point[][])
    : (feature.geometry.coordinates as Point[][][]).flat();
}
function outline(feature: Feature) {
  return rings(feature)
    .map(
      (ring) =>
        ring
          .map(
            (point, index) =>
              `${index ? "L" : "M"}${project(point)
                .map((value) => value.toFixed(1))
                .join(",")}`,
          )
          .join(" ") + "Z",
    )
    .join(" ");
}
function centroid(feature: Feature): Point {
  const ring = rings(feature).reduce(
    (a, b) => (a.length > b.length ? a : b),
    [] as Point[],
  );
  const x = ring.map((p) => p[0]),
    y = ring.map((p) => p[1]);
  return project([
    (Math.max(...x) + Math.min(...x)) / 2,
    (Math.max(...y) + Math.min(...y)) / 2,
  ]);
}

export function StateMap({ chart }: { chart: ChartSpec }) {
  const [geography, setGeography] = useState<Geography | null>(null);
  const [table, setTable] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => {
    fetch(asset("/data/brazil-states.geojson"))
      .then((r) => (r.ok ? r.json() : null))
      .then(setGeography)
      .catch(() => {});
  }, []);
  if (!geography) return null;
  const series = chart.series[0];
  const states = new Map(chart.data.map((row) => [String(row[chart.x]), row]));
  const values = chart.data.map((row) => Number(row[series.key] || 0));
  const min = Math.min(...values),
    max = Math.max(...values);
  const active = selected ? states.get(selected) : null;
  return (
    <section className="state-map-section" data-chart="state-geography">
      <div className="chart-heading">
        <div>
          <span className="eyebrow">THE GEOGRAPHY OF DELIVERY</span>
          <h2>Where should operations look first?</h2>
        </div>
        <div className="view-toggle" role="group" aria-label="State map view">
          <button aria-pressed={!table} onClick={() => setTable(false)}>
            Map
          </button>
          <button aria-pressed={table} onClick={() => setTable(true)}>
            Table
          </button>
        </div>
      </div>
      {table ? (
        <DataGrid rows={chart.data} columns={[chart.x, series.key]} />
      ) : (
        <div className="state-map-layout">
          <svg
            viewBox="0 0 500 500"
            className="state-map"
            role="img"
            aria-label={`${series.label} by Brazilian state`}
          >
            <title>{series.label} by Brazilian state</title>
            {geography.features.map((feature) => {
              const uf = feature.properties.uf;
              const row = states.get(uf);
              const value = row?.[series.key];
              const available = typeof value === "number";
              const level = available
                ? Math.min(
                    8,
                    Math.floor(((value - min) / (max - min || 1)) * 8),
                  )
                : 0;
              const center = centroid(feature);
              return (
                <g key={uf}>
                  <path
                    d={outline(feature)}
                    fillRule="evenodd"
                    fill={available ? `var(--seq-${level})` : "var(--soft)"}
                    stroke={uf === selected ? "var(--ink)" : "var(--paper)"}
                    strokeWidth={uf === selected ? 2 : 1.4}
                    data-series={series.key}
                    tabIndex={0}
                    aria-label={`${feature.properties.name || uf}: ${format(value, chart.unit)}`}
                    onMouseEnter={() => setSelected(uf)}
                    onMouseLeave={() => setSelected(null)}
                    onFocus={() => setSelected(uf)}
                    onBlur={() => setSelected(null)}
                  >
                    <title>
                      {feature.properties.name || uf}:{" "}
                      {format(value, chart.unit)}
                    </title>
                  </path>
                  {uf !== "DF" && (
                    <text
                      x={center[0]}
                      y={center[1]}
                      textAnchor="middle"
                      fill={level >= 5 ? "var(--paper)" : "var(--ink)"}
                      fontSize="10"
                      pointerEvents="none"
                    >
                      {uf}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
          <aside className="map-reading">
            <span className="eyebrow">
              {selected ? "SELECTED STATE" : "READING THE MAP"}
            </span>
            <h3>{selected || "The last mile varies."}</h3>
            {active ? (
              <>
                <strong className="map-value">
                  {format(active[series.key], chart.unit)}
                </strong>
                <p>{series.label}</p>
              </>
            ) : (
              <p>
                Hover or focus a state to inspect its measure. A darker fill
                represents a higher observed value in the light theme.
              </p>
            )}
            <div
              className="map-scale"
              aria-label={`${series.label}: ${format(min, chart.unit)} to ${format(max, chart.unit)}`}
            >
              {Array.from({ length: 9 }, (_, i) => (
                <i key={i} style={{ background: `var(--seq-${i})` }} />
              ))}
            </div>
            <div className="range-labels">
              <span>{format(min, chart.unit)}</span>
              <span>{format(max, chart.unit)}</span>
            </div>
            <p className="caption">
              The map describes observed orders. State differences can reflect
              seller mix, distance, and order composition.
            </p>
          </aside>
        </div>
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
      <p className="geography-credit">
        Boundaries: Natural Earth, public domain.
      </p>
    </section>
  );
}
