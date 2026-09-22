export type Cell = string | number | boolean | null;
export type Row = Record<string, Cell>;
export type Unit = "BRL" | "percent" | "number" | "days" | string;
export interface ChartSpec {
  id: string;
  title: string;
  type: "line" | "area" | "bar" | "heatmap" | "scatter";
  x: string;
  series: { key: string; label: string }[];
  data: Row[];
  callout: string;
  query: string;
  unit?: Unit;
  censored_key?: string;
}
export interface DataTable {
  title: string;
  columns: string[];
  rows: Row[];
}
export interface Question {
  id: string | number;
  slug: string;
  title: string;
  answer: string;
  method: string;
  limitations: string[];
  north_star_link: string;
  charts: ChartSpec[];
  tables?: DataTable[];
  metrics?: Record<string, unknown>;
  query: string;
}
export type SchemaColumn = string | { name: string; type: string };
export const columnName = (column: SchemaColumn) =>
  typeof column === "string" ? column : column.name;
export interface WarehouseTable {
  name: string;
  file?: string;
  columns?: SchemaColumn[];
  rows?: number;
}
export interface Manifest {
  metadata: {
    backend: string;
    as_of: string;
    generated_at: string;
    order_count: number;
    data_hash?: string;
    censoring_days?: Record<string, number>;
  };
  questions: Record<string, Question>;
  kpis: {
    key: string;
    label: string;
    value: number;
    unit: Unit;
    detail: string;
  }[];
  insights: {
    title: string;
    text: string;
    slug: string;
    query: string;
    materiality: number;
  }[];
  quality: {
    quarantine: Row[];
    reconciliation: Row[];
    dbt: { passed: number; failed: number; total: number };
    censoring: Row[];
  };
  assistant: {
    scorecard: Row[];
    examples: (string | { question: string; sql?: string })[];
    [key: string]: unknown;
  };
  warehouse?: { tables: WarehouseTable[] };
  notebooks?: { title: string; file: string; description?: string }[];
  capabilities?: Record<string, unknown>;
}
export const routes = [
  "growth",
  "customers",
  "experience",
  "forecast",
  "logistics",
  "basket",
  "anomalies",
  "sellers",
  "quality",
  "ask",
  "explore",
  "notebooks",
  "warehouse",
  "report",
] as const;
export const asset = (path: string) =>
  `${process.env.NEXT_PUBLIC_BASE_PATH || ""}${path.startsWith("/") ? path : `/${path}`}`;
export function format(
  value: Cell | undefined,
  unit?: Unit,
  compact = false,
): string {
  if (value === null || value === undefined) return "Not observed";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value !== "number") return value;
  if (!Number.isFinite(value)) return "Not available";
  const options: Intl.NumberFormatOptions = {
    maximumFractionDigits: compact ? 1 : 2,
    notation: compact ? "compact" : "standard",
  };
  if (unit === "BRL")
    return new Intl.NumberFormat("en-US", {
      ...options,
      style: "currency",
      currency: "BRL",
      currencyDisplay: "narrowSymbol",
    }).format(value);
  if (unit === "percent")
    return new Intl.NumberFormat("en-US", {
      ...options,
      style: "percent",
      maximumFractionDigits: 1,
    }).format(value);
  return (
    new Intl.NumberFormat("en-US", options).format(value) +
    (unit === "days" ? " days" : "")
  );
}
export const humanize = (text: string) =>
  text.replaceAll("_", " ").replace(/\b\w/g, (s) => s.toUpperCase());
