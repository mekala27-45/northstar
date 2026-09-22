import { asset, type Cell, type Row, type WarehouseTable } from "./types";
import { validateSql } from "./sql";
import type { AsyncDuckDB, AsyncDuckDBConnection } from "@duckdb/duckdb-wasm";
let connection: Promise<{
  db: AsyncDuckDB;
  conn: AsyncDuckDBConnection;
  tables: string[];
}> | null = null;
export const defaultTables: WarehouseTable[] = [
  { name: "metric_orders", file: "metric_orders.parquet" },
  { name: "fact_orders", file: "fact_orders.parquet" },
];
async function initialize(tables: WarehouseTable[]) {
  const duckdb = await import("@duckdb/duckdb-wasm/dist/duckdb-browser.mjs");
  const bundle = await duckdb.selectBundle({
    mvp: {
      mainModule: asset("/vendor/duckdb-mvp.wasm"),
      mainWorker: asset("/vendor/duckdb-browser-mvp.worker.js"),
    },
    eh: {
      mainModule: asset("/vendor/duckdb-eh.wasm"),
      mainWorker: asset("/vendor/duckdb-browser-eh.worker.js"),
    },
  });
  const worker = new Worker(bundle.mainWorker!);
  const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), worker);
  await db.instantiate(bundle.mainModule, bundle.pthreadWorker);
  const conn = await db.connect();
  const names: string[] = [];
  for (const table of tables) {
    if (!/^[a-z][a-z0-9_]*$/.test(table.name)) continue;
    const file = table.file || `${table.name}.parquet`;
    if (!/^[a-zA-Z0-9_./-]+\.parquet$/.test(file) || file.includes(".."))
      continue;
    const url = new URL(
      asset(file.startsWith("/") ? file : `/data/${file}`),
      location.origin,
    ).href;
    await db.registerFileURL(
      `${table.name}.parquet`,
      url,
      duckdb.DuckDBDataProtocol.HTTP,
      true,
    );
    await conn.query(
      `CREATE VIEW ${table.name} AS SELECT * FROM read_parquet('${table.name}.parquet')`,
    );
    names.push(table.name);
  }
  return { db, conn, tables: names };
}
export async function queryWarehouse(
  sql: string,
  tables: WarehouseTable[] = defaultTables,
): Promise<{ rows: Row[]; columns: string[]; elapsed: number }> {
  const safe = validateSql(
    sql,
    tables.map((t) => t.name),
  );
  const start = performance.now();
  if (!connection)
    connection = initialize(tables).catch((error) => {
      connection = null;
      throw error;
    });
  const { db, conn } = await connection;
  let timeout: ReturnType<typeof setTimeout> | undefined;
  try {
    const query = conn.query(
      `SELECT * FROM (${safe}) AS northstar_result LIMIT 1000`,
    );
    const result = await Promise.race([
      query,
      new Promise<never>((_, reject) => {
        timeout = setTimeout(() => {
          void db.terminate();
          connection = null;
          reject(
            Error(
              "Query stopped after the time limit. Narrow the date range or select fewer columns.",
            ),
          );
        }, 12000);
      }),
    ]);
    const columns = result.schema.fields.map((f) => f.name);
    const rows = result.toArray().map((row) =>
      Object.fromEntries(
        columns.map((key, index) => {
          const v = row[key] as unknown;
          const type = result.schema.fields[index].type.toString();
          if (v !== null && v !== undefined && /date|timestamp/i.test(type)) {
            const date = v instanceof Date ? v : new Date(Number(v));
            return [
              key,
              /timestamp/i.test(type)
                ? date
                    .toISOString()
                    .replace("T", " ")
                    .replace(/\.000Z$/, "")
                : date.toISOString().slice(0, 10),
            ];
          }
          return [
            key,
            typeof v === "bigint"
              ? Number(v)
              : v instanceof Date
                ? v.toISOString()
                : typeof v === "object" && v !== null
                  ? String(v)
                  : (v as Cell),
          ];
        }),
      ),
    ) as Row[];
    return { rows, columns, elapsed: performance.now() - start };
  } finally {
    if (timeout) clearTimeout(timeout);
  }
}
