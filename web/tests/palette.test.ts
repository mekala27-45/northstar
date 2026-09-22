import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
test("palette gate accepts specified colors", () => {
  const result = spawnSync(process.execPath, ["scripts/validate_palette.mjs"], {
    encoding: "utf8",
  });
  assert.equal(result.status, 0, result.stdout + result.stderr);
});
test("palette gate rejects indistinguishable marks", () => {
  const result = spawnSync(
    process.execPath,
    [
      "scripts/palette_core.cjs",
      "#2457A6,#2457A6",
      "--surface",
      "#F7F4EE",
      "--json",
    ],
    { encoding: "utf8" },
  );
  assert.equal(result.status, 1);
});
test("palette gate refuses an empty palette", () => {
  const result = spawnSync(
    process.execPath,
    ["scripts/palette_core.cjs", "", "--json"],
    { encoding: "utf8" },
  );
  assert.equal(result.status, 2);
});
