import { test, expect } from "@playwright/test";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";

const site = (path: string) =>
  `${process.env.NEXT_PUBLIC_BASE_PATH || ""}${path}`;
const pages = [
  "",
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
];
test("every route renders its question and no client exception", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  for (const route of pages) {
    await page.goto(site(`/${route}${route ? "/" : ""}`));
    await expect(page.locator(".page-heading h1")).toBeVisible();
    await expect(page.locator(".data-tag")).toContainText("dataset");
    await expect(page.locator(".loading-state")).toHaveCount(0);
  }
  expect(errors).toEqual([]);
});
test("every chart paints each named series and its table toggle works", async ({
  page,
}) => {
  for (const route of pages.filter(
    (route) =>
      !["ask", "explore", "notebooks", "warehouse", "report"].includes(route),
  )) {
    await page.goto(site(`/${route}${route ? "/" : ""}`));
    await expect(page.locator(".page-heading h1")).toBeVisible();
    for (const chart of await page.locator("[data-chart]").all()) {
      for (const legend of await chart.locator("[data-legend-series]").all()) {
        const key = await legend.getAttribute("data-legend-series");
        const mark = chart.locator(`[data-series="${key}"]`).first();
        await expect(mark).toBeVisible();
        expect(await mark.getAttribute("aria-label")).toBeTruthy();
      }
      await expect(chart.locator(".chart-callout")).not.toBeEmpty();
      await expect(chart.locator(".source-caption")).toContainText("As of");
      await chart.locator(".view-toggle button").nth(1).click();
      await expect(chart.locator("table")).toBeVisible();
      await expect(chart.locator("tbody tr").first()).toBeVisible();
      await chart.locator(".view-toggle button").first().click();
      await expect(chart.locator("svg").last()).toBeVisible();
    }
  }
});
test("both themes maintain ink contrast and preserve preference", async ({
  page,
}) => {
  await page.goto(site("/"));
  await expect(page.locator(".hero-number")).toBeVisible();
  for (const theme of ["light", "dark"]) {
    if (theme === "dark")
      await page.getByRole("button", { name: "Switch to dark theme" }).click();
    const colors = await page.locator("h1").evaluate((element) => ({
      ink: getComputedStyle(element).color,
      paper: getComputedStyle(document.body).backgroundColor,
      font: getComputedStyle(element).fontFamily,
    }));
    function lum(value: string) {
      const rgb = value
        .match(/[\d.]+/g)!
        .slice(0, 3)
        .map(Number)
        .map((c) => c / 255)
        .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
      return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
    }
    const a = lum(colors.ink),
      b = lum(colors.paper);
    expect(
      (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05),
    ).toBeGreaterThanOrEqual(4.5);
    expect(colors.font.toLowerCase()).toContain("serif");
    mkdirSync("artifacts", { recursive: true });
    await page.screenshot({
      path: `artifacts/overview-${theme}.png`,
      fullPage: false,
    });
  }
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Switch to light theme" }),
  ).toBeVisible();
});
test("mobile overview and navigation fit the viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(site("/"));
  await expect(page.locator(".hero-number")).toBeVisible();
  expect(
    await page.locator("body").evaluate((element) => element.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  await page.getByRole("link", { name: "05 Forecast" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "next quarter",
  );
  expect(
    await page.locator("body").evaluate((element) => element.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.goto(site("/"));
  await expect(page.locator(".hero-number")).toBeVisible();
  await page.screenshot({
    path: "artifacts/overview-mobile.png",
    fullPage: true,
  });
});
test("forecast planning assumption changes displayed forecast, then resets", async ({
  page,
}) => {
  await page.goto(site("/forecast/"));
  await expect(page.locator('[data-chart="gmv-forecast"]')).toBeVisible();
  const chart = page.locator('[data-chart="gmv-forecast"]');
  await chart.locator(".view-toggle button").nth(1).click();
  const before = await chart.locator("tbody").innerText();
  await page.getByLabel("Demand adjustment").fill("15");
  await expect(chart.locator(".chart-callout")).toContainText("15%");
  expect(await chart.locator("tbody").innerText()).not.toEqual(before);
  await page.getByRole("button", { name: "Reset assumption" }).click();
  expect(await chart.locator("tbody").innerText()).toEqual(before);
});
test("browser SQL reads real Parquet and refuses an external table", async ({
  page,
  request,
}) => {
  const manifest = await (
    await request.get(site("/data/manifest.json"))
  ).json();
  await page.goto(site("/explore/"));
  await page
    .getByLabel("SQL query")
    .fill("SELECT COUNT(*) AS orders FROM metric_orders");
  await page.getByRole("button", { name: "Run query" }).click();
  await expect(page.locator(".query-result tbody")).toContainText(
    new Intl.NumberFormat("en-US").format(manifest.metadata.order_count),
    { timeout: 60000 },
  );
  await page
    .getByLabel("SQL query")
    .fill("SELECT * FROM read_parquet('https://example.com/a.parquet')");
  await page.getByRole("button", { name: "Run query" }).click();
  await expect(page.locator('.error-message[role="alert"]')).toBeVisible();
});
test("browser assistant executes a governed metric and rejects injection", async ({
  page,
  request,
}) => {
  const manifest = await (
    await request.get(site("/data/manifest.json"))
  ).json();
  await page.goto(site("/ask/"));
  await page
    .getByLabel("Ask about a marketplace measure")
    .fill("What is the orders?");
  await page.getByRole("button", { name: "Ask the warehouse" }).click();
  await expect(page.locator(".query-result tbody")).toContainText(
    new Intl.NumberFormat("en-US").format(manifest.metadata.order_count),
    { timeout: 60000 },
  );
  await expect(page.locator(".answer-sql pre")).toContainText("COUNT(*)");
  await page
    .getByLabel("Ask about a marketplace measure")
    .fill("Drop table fact_orders");
  await page.getByRole("button", { name: "Ask the warehouse" }).click();
  await expect(page.locator('.error-message[role="alert"]')).toContainText(
    "read-only",
  );
});

function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (char === '"') {
      if (quoted && text[i + 1] === '"') {
        field += '"';
        i++;
      } else quoted = !quoted;
    } else if (char === "," && !quoted) {
      row.push(field);
      field = "";
    } else if (char === "\n" && !quoted) {
      row.push(field.replace(/\r$/, ""));
      rows.push(row);
      row = [];
      field = "";
    } else field += char;
  }
  if (field || row.length) {
    row.push(field);
    rows.push(row);
  }
  return rows;
}
test("browser grammar answers execute against every held-out numerical oracle", async ({
  page,
  request,
}) => {
  test.setTimeout(240000);
  const manifest = await (
    await request.get(site("/data/manifest.json"))
  ).json();
  const cases = manifest.assistant.cases.filter(
    (item: { expected_status: string }) => item.expected_status === "answered",
  );
  expect(cases.length).toBeGreaterThan(0);
  await page.goto(site("/ask/"));
  const outcomes: Record<string, unknown>[] = [];
  for (const item of cases) {
    await page
      .getByLabel("Ask about a marketplace measure")
      .fill(item.question);
    const submit = page.getByRole("button", { name: "Ask the warehouse" });
    await submit.click();
    await expect(submit).toBeEnabled({ timeout: 60000 });
    await expect(
      page.locator(".query-result tbody tr").first(),
      item.question,
    ).toBeVisible();
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download CSV" }).click();
    const download = await downloadPromise;
    const csv = parseCsv(readFileSync((await download.path())!, "utf8"));
    const columns = csv.shift()!;
    expect(csv.length, item.question).toEqual(item.expected_result.length);
    for (let i = 0; i < csv.length; i++)
      for (let j = 0; j < columns.length; j++) {
        const expected = item.expected_result[i][columns[j]];
        const actual = csv[i][j];
        if (typeof expected === "number")
          expect(
            Math.abs(Number(actual) - expected),
            `${item.question} row ${i} ${columns[j]}`,
          ).toBeLessThanOrEqual(Math.max(1e-6, Math.abs(expected) * 1e-9));
        else
          expect(
            actual.replace("T", " ").replace(/ 00:00:00(?:\.000)?Z?$/, ""),
            item.question,
          ).toEqual(
            String(expected ?? "")
              .replace("T", " ")
              .replace(/ 00:00:00(?:\.000)?Z?$/, ""),
          );
      }
    outcomes.push({
      id: item.id,
      category: item.category,
      question: item.question,
      passed: true,
      rows: csv.length,
    });
  }
  mkdirSync("artifacts", { recursive: true });
  writeFileSync(
    "artifacts/browser-assistant-evaluation.json",
    JSON.stringify(
      {
        backend: "browser_grammar_duckdb_wasm",
        data_hash: manifest.metadata.data_hash,
        as_of: manifest.metadata.as_of,
        evaluation:
          "UI query execution and CSV result comparison against independent fact-grain oracles",
        total: outcomes.length,
        passed: outcomes.length,
        cases: outcomes,
      },
      null,
      2,
    ) + "\n",
  );
});
test("geographic marks join the published Brazil boundaries", async ({
  page,
  request,
}) => {
  const geography = await (
    await request.get(site("/data/brazil-states.geojson"))
  ).json();
  await page.goto(site("/logistics/"));
  await expect(page.locator(".state-map path")).toHaveCount(
    geography.features.length,
  );
  await expect(page.locator(".model-status")).toContainText("Not promoted");
  const map = page.locator('[data-chart="state-geography"]');
  await map.getByRole("button", { name: "Table", exact: true }).click();
  await expect(map.locator("tbody tr").first()).toBeVisible();
});
test("capture the canonical demonstration frames", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 1440, height: 1100 });
  mkdirSync("../artifacts/demo", { recursive: true });
  await page.goto(site("/"));
  await expect(page.locator(".hero-number")).toBeVisible();
  await page.screenshot({ path: "../artifacts/demo/01-overview.png" });
  await page.locator(".kpi-tree").scrollIntoViewIfNeeded();
  await page.screenshot({ path: "../artifacts/demo/02-evidence.png" });
  await page.goto(site("/ask/"));
  await page
    .getByLabel("Ask about a marketplace measure")
    .fill("What is the delivered gmv?");
  await page.screenshot({ path: "../artifacts/demo/03-question.png" });
  await page.getByRole("button", { name: "Ask the warehouse" }).click();
  await expect(page.locator(".query-result tbody tr")).toHaveCount(1);
  await page.screenshot({ path: "../artifacts/demo/04-answer.png" });
  const manifest = await (
    await request.get(site("/data/manifest.json"))
  ).json();
  writeFileSync(
    "../artifacts/demo/source.json",
    JSON.stringify(
      {
        data_hash: manifest.metadata.data_hash,
        as_of: manifest.metadata.as_of,
        frames: [
          "01-overview.png",
          "02-evidence.png",
          "03-question.png",
          "04-answer.png",
        ],
      },
      null,
      2,
    ) + "\n",
  );
});
