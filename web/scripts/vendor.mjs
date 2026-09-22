import { copyFile, mkdir } from "node:fs/promises";
import { join } from "node:path";
const destination = join(process.cwd(), "public", "vendor");
await mkdir(destination, { recursive: true });
for (const file of [
  "duckdb-mvp.wasm",
  "duckdb-eh.wasm",
  "duckdb-browser-mvp.worker.js",
  "duckdb-browser-eh.worker.js",
]) {
  await copyFile(
    join(process.cwd(), "node_modules", "@duckdb", "duckdb-wasm", "dist", file),
    join(destination, file),
  );
}
for (const family of ["source-serif-4", "source-sans-3", "source-code-pro"]) {
  await copyFile(
    join(process.cwd(), "node_modules", "@fontsource-variable", family, "LICENSE"),
    join(destination, `LICENSE-${family}.txt`),
  );
}
console.log("DuckDB browser runtime copied for local hosting.");
