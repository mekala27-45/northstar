import parserPackage from "node-sql-parser";
const { Parser } = parserPackage;
const parser = new Parser();
const forbidden =
  /\b(insert|update|delete|drop|create|alter|truncate|copy|attach|detach|install|load|pragma|call|export|import|secret|grant|revoke|vacuum|set|reset|execute|prepare|read_csv|read_parquet|read_json|httpfs|sqlite_scan|postgres_scan|glob|query_table|query|range|generate_series|read_blob|read_text)\b/i;
const allowedFunctions = new Set([
  "sum",
  "count",
  "avg",
  "min",
  "max",
  "round",
  "coalesce",
  "nullif",
  "date_trunc",
  "strftime",
  "extract",
  "date_part",
  "lower",
  "upper",
  "abs",
  "greatest",
  "least",
  "cast",
  "try_cast",
  "row_number",
  "rank",
  "dense_rank",
  "lag",
  "lead",
  "first_value",
  "last_value",
  "stddev",
  "stddev_samp",
  "variance",
  "percentile_cont",
  "median",
  "concat",
  "substring",
  "length",
  "floor",
  "ceil",
  "ceiling",
]);
/** A conservative AST allowlist. Unrecognized SQL is refused before DuckDB sees it. */
export function validateSql(sql: string, allowedTables: string[]): string {
  const clean = sql.trim().replace(/;\s*$/, "");
  if (!clean || clean.length > 8000)
    throw Error("Enter one read-only query of at most 8,000 characters.");
  if (!allowedTables.length)
    throw Error("No warehouse tables have been registered.");
  if (/--|\/\*|\*\/|\$|;|https?:|file:|\\/i.test(clean))
    throw Error(
      "Comments, multiple statements, external locations, and parameters are not allowed.",
    );
  const identifiers = clean.replace(/'(?:''|[^'])*'/g, "''");
  if (forbidden.test(identifiers) || !/^\s*(select|with)\b/i.test(clean))
    throw Error(
      "Only SELECT queries over the published warehouse are allowed.",
    );
  let ast: unknown;
  let tables: string[];
  try {
    ast = parser.astify(clean, { database: "Postgresql" });
    tables = parser.tableList(clean, { database: "Postgresql" });
  } catch {
    throw Error(
      "This SQL could not be validated. Use a standard SELECT with named warehouse tables.",
    );
  }
  const statements = Array.isArray(ast) ? ast : [ast];
  if (
    statements.length !== 1 ||
    (statements[0] as { type?: string })?.type !== "select"
  )
    throw Error("Only one SELECT statement is allowed.");
  const ctes = new Set<string>();
  function walk(value: unknown) {
    if (Array.isArray(value)) {
      value.forEach(walk);
      return;
    }
    if (!value || typeof value !== "object") return;
    const node = value as Record<string, unknown>;
    if (node.with && Array.isArray(node.with))
      for (const cte of node.with as { name?: { value?: string } }[])
        if (cte.name?.value) ctes.add(cte.name.value.toLowerCase());
    if (node.type === "function") {
      const name = node.name as { name?: { value?: string }[] } | string;
      const text =
        typeof name === "string"
          ? name
          : (name?.name || []).map((n) => n.value || "").join(".");
      if (!allowedFunctions.has(text.toLowerCase()))
        throw Error(`Function ${text || "unknown"} is not allowlisted.`);
    }
    if (
      node.type === "select" &&
      (node.into as { position?: string } | null)?.position
    )
      throw Error("SELECT INTO is not allowed.");
    if (node.db)
      throw Error("Cross-database and system-schema queries are not allowed.");
    Object.values(node).forEach(walk);
  }
  walk(ast);
  const tableSet = new Set(allowedTables.map((t) => t.toLowerCase()));
  for (const ref of tables) {
    const table = ref.split("::").at(-1)?.toLowerCase() || "";
    if (!tableSet.has(table) && !ctes.has(table))
      throw Error(`Table ${table} is not in the published warehouse.`);
  }
  if (!tables.length) throw Error("Choose a published table for this query.");
  return clean;
}

export { grammarQuestion } from "./grammar.ts";
