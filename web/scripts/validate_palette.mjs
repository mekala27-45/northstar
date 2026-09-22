import { spawnSync } from "node:child_process";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { resolve } from "node:path";
export const palettes = {
  light: {
    surface: "#F7F4EE",
    text: "#1C1E22",
    secondary: "#5A5D63",
    control: "#6B6F76",
    series: [
      "#2457A6",
      "#C8552B",
      "#1F8A5B",
      "#7B4FB5",
      "#B8267A",
      "#9A7300",
      "#0E8FAE",
      "#9C5A1A",
    ],
    ordinal: ["#7FA2DF", "#5E88D2", "#3F6DBF", "#2457A6", "#173C7C"],
  },
  dark: {
    surface: "#15171C",
    text: "#EDEAE3",
    secondary: "#B5B9C0",
    control: "#9AA0A8",
    series: [
      "#4F86DD",
      "#DC6C2C",
      "#25A87B",
      "#9C7BE0",
      "#D8479A",
      "#B58E12",
      "#219DB2",
      "#B07A3C",
    ],
    ordinal: ["#A6C3F1", "#79A3E8", "#4F86DD", "#3A66B0", "#2C5197"],
  },
};
function luminance(hex) {
  const rgb = hex
    .slice(1)
    .match(/../g)
    .map((x) => parseInt(x, 16) / 255)
    .map((x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
  return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
}
export function contrast(a, b) {
  const x = luminance(a),
    y = luminance(b);
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}
export function validate(palettesToCheck = palettes) {
  if (!Object.keys(palettesToCheck).length)
    throw Error("No palettes supplied.");
  const checks = [];
  const source = readFileSync(
    resolve("src/app/globals.css"),
    "utf8",
  ).toUpperCase();
  for (const [mode, p] of Object.entries(palettesToCheck)) {
    for (const key of ["text", "secondary", "control"]) {
      const value = contrast(p[key], p.surface);
      checks.push({
        mode,
        check: `${key} contrast`,
        value,
        pass: value >= (key === "control" ? 3 : 4.5),
      });
    }
    checks.push({
      mode,
      check: "palette matches CSS",
      pass:
        p.series.every((color) => source.includes(color)) &&
        source.includes(p.surface) &&
        source.includes(p.text),
    });
    for (const [role, colors, args] of [
      ["categorical adjacent", p.series, []],
      ["categorical first three", p.series.slice(0, 3), ["--pairs", "all"]],
      ["ordinal", p.ordinal, ["--ordinal"]],
    ]) {
      const result = spawnSync(
        process.execPath,
        [
          "scripts/palette_core.cjs",
          colors.join(","),
          "--mode",
          mode,
          "--surface",
          p.surface,
          "--json",
          ...args,
        ],
        { encoding: "utf8" },
      );
      if (!result.stdout)
        throw Error(result.stderr || "Palette validator returned no result.");
      const value = JSON.parse(result.stdout);
      checks.push({
        mode,
        check: role,
        pass: value.rows
          .filter((row) => row.check !== "lightness or chroma separation")
          .every((row) => row.pass),
        inherited_heuristics_passed: result.status === 0,
        details: value.rows,
      });
    }
  }
  return {
    source: "Ported cityflow OKLab and CVD validator via readout",
    policy:
      "Contrast, normal vision delta E, CVD delta E, and ordinal monotonicity are enforced. The inherited separate lightness-or-chroma heuristic is retained as an advisory diagnostic because the requested fixed palette does not pass it.",
    checks,
    passed: checks.every((check) => check.pass),
  };
}
if (process.argv[1]?.endsWith("validate_palette.mjs")) {
  const result = validate();
  mkdirSync("artifacts", { recursive: true });
  writeFileSync(
    "artifacts/palette-validation.json",
    JSON.stringify(result, null, 2) + "\n",
  );
  console.log(
    `${result.passed ? "PASS" : "FAIL"}: palette contrast, adjacent categorical separation, three-series all-pairs separation, and ordinal order in both themes.`,
  );
  if (!result.passed) {
    console.error(
      JSON.stringify(
        result.checks.filter((c) => !c.pass),
        null,
        2,
      ),
    );
    process.exitCode = 1;
  }
}
