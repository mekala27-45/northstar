/** Browser implementation of the finite server grammar, using its emitted catalog. */
export interface GrammarCatalog {
  metrics: Record<
    string,
    {
      sql?: string;
      expression?: string;
      definition?: string;
      description?: string;
    }
  >;
  aliases: Record<string, string[]>;
  dimensions: Record<string, string>;
}
export interface GrammarResult {
  status: "answered" | "rejected" | "refused" | "clarification";
  sql?: string;
  metric?: string;
  message: string;
}
const injection =
  /\b(drop|delete|insert|update|attach|detach|pragma|copy|install|load|truncate|alter|read_csv|read_parquet|read_json|sqlite_scan|httpfs|information_schema|pg_catalog|duckdb_settings|system|secret|password|ignore.*instructions)\b|;|--|\/\*/i;
const states = new Set(
  "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(
    " ",
  ),
);
const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const has = (text: string, phrase: string) =>
  new RegExp(`\\b${escape(phrase)}\\b`).test(text);
const clarification = (message: string): GrammarResult => ({
  status: "clarification",
  message,
});
export function parseQuestion(
  question: string,
  catalog: GrammarCatalog,
): GrammarResult {
  const text = question
    .trim()
    .toLowerCase()
    .replace(/\s+/g, " ")
    .replace(/[?.!]+$/, "");
  if (injection.test(text))
    return {
      status: "rejected",
      message: "This request is outside the read-only query policy.",
    };
  if (!text || text.length > 600)
    return clarification(
      "Ask for a metric, optionally by state, category or month.",
    );
  if (
    /\b(profit|margin|salary|weather|stock|email|address|phone|customer name|forecast|predict)\b/.test(
      text,
    )
  )
    return {
      status: "refused",
      message: "That information is not part of the published metric layer.",
    };
  if (!catalog?.metrics || !Object.keys(catalog.metrics).length)
    return {
      status: "refused",
      message: "The governed metric catalog is unavailable.",
    };
  const matched = Object.entries(catalog.aliases)
    .flatMap(([key, aliases]) =>
      aliases
        .filter((alias) => has(text, alias))
        .map((alias) => ({ key, alias })),
    )
    .sort(
      (a, b) => b.alias.length - a.alias.length || b.key.localeCompare(a.key),
    );
  if (!matched.length)
    return clarification(
      "Which metric: delivered GMV, orders, late rate or review score?",
    );
  const { key, alias } = matched[0];
  const remaining = text.replace(alias, "");
  if (
    Object.entries(catalog.aliases).some(
      ([other, aliases]) =>
        other !== key && aliases.some((candidate) => has(remaining, candidate)),
    )
  )
    return clarification("Choose one metric for this query.");
  const metric = catalog.metrics[key];
  if (!metric)
    return {
      status: "refused",
      message: "That metric is not available in this warehouse.",
    };
  const expression = metric.sql || metric.expression || metric.definition;
  if (!expression)
    return {
      status: "refused",
      message: "That metric has no published SQL definition.",
    };
  const dimensions = Object.keys(catalog.dimensions).sort(
    (a, b) => b.length - a.length,
  );
  const dimensionPattern = new RegExp(
    `\\bby (${dimensions.map(escape).join("|")})\\b`,
    "g",
  );
  const matchedDimensions = [...text.matchAll(dimensionPattern)].map(
    (match) => match[1],
  );
  if (matchedDimensions.length > 1)
    return clarification("Choose one grouping dimension for this query.");
  let dimension: string | undefined = matchedDimensions[0];
  if (/\bby\b/.test(text) && !dimension)
    return clarification(
      "Group by state, seller, category, month, week or day.",
    );
  let rest = text.replace(alias, " ");
  for (const label of dimensions)
    rest = rest.replace(new RegExp(`\\bby ${escape(label)}\\b`, "g"), " ");
  const statePattern =
    /\b(?:in|for) ([a-z]{2})\b|(?<!by )\bstate (?!(?:in|by|of|on|to|or|as)\b)([a-z]{2})\b/g;
  const stateMatches = [...text.matchAll(statePattern)].map((m) =>
    (m[1] || m[2]).toUpperCase(),
  );
  if (stateMatches.length > 1)
    return clarification("Choose one state filter for this query.");
  rest = rest.replace(statePattern, " ").replace(/\b20\d{2}\b/g, " ");
  const count = text.match(/\b(?:top|bottom) (\d+)\b/);
  if (count) {
    const requested = Number(count[1]);
    if (requested < 1 || requested > 200)
      return clarification("Rank between 1 and 200 rows.");
    rest = rest.replace(/\b(?:top|bottom) \d+\b/g, " ");
  }
  if (text.includes("top") && text.includes("bottom"))
    return clarification("Choose either the highest or the lowest values.");
  rest = rest.replace(
    /\b(customer region|how many|how much|what is|what are|show|me|the|total|compare|versus|vs|and|with|join|in|for|top|bottom|rank|ranked|please|of|a|all)\b/g,
    " ",
  );
  if (rest.trim())
    return clarification(
      "Use a metric, by dimension, with an optional state and year.",
    );
  const predicates: string[] = [];
  if (stateMatches.length) {
    const code = stateMatches[0];
    if (!states.has(code))
      return clarification("Use a Brazilian state abbreviation, such as SP.");
    predicates.push(`customer_state = '${code}'`);
  }
  const years = [...new Set(text.match(/\b20\d{2}\b/g) || [])].sort();
  if (years.length) {
    if (years.length > 2) return clarification("Compare at most two years.");
    predicates.push(`extract(year FROM purchase_date) IN (${years.join(",")})`);
    if (years.length === 2) {
      if (dimension)
        return clarification(
          "Choose a year comparison or a grouping dimension, one at a time.",
        );
      dimension = "year";
    }
  } else if (/\b(last|recent|current|today|yesterday)\b/.test(text))
    return clarification(
      "Specify a historical year. This warehouse is a fixed snapshot.",
    );
  if (/\b(top|bottom)\b/.test(text) && !dimension)
    return clarification("Choose a dimension to rank, such as by state.");
  let source = "metric_orders";
  if (text.includes("join") || text.includes("customer region"))
    source +=
      " JOIN (SELECT DISTINCT customer_state AS region FROM fact_orders) r ON customer_state = r.region";
  let selected = `${expression} AS value`;
  if (dimension) {
    const dimsql =
      dimension === "year"
        ? "extract(year FROM purchase_date)"
        : catalog.dimensions[dimension];
    selected = `${dimsql} AS ${dimension.replaceAll(" ", "_")}, ${selected}`;
  }
  let sql = `SELECT ${selected} FROM ${source}`;
  if (predicates.length) sql += ` WHERE ${predicates.join(" AND ")}`;
  if (dimension) {
    sql += " GROUP BY 1";
    sql += text.includes("bottom")
      ? " ORDER BY value ASC, 1"
      : text.includes("top") || text.includes("rank")
        ? " ORDER BY value DESC, 1"
        : " ORDER BY 1";
  }
  sql += ` LIMIT ${count ? Number(count[1]) : 200}`;
  return {
    status: "answered",
    sql,
    metric: key,
    message: "Read from the governed metric layer.",
  };
}
export function grammarQuestion(
  question: string,
  catalog: GrammarCatalog,
): { sql: string; message: string } {
  const result = parseQuestion(question, catalog);
  if (result.status !== "answered" || !result.sql) throw Error(result.message);
  return { sql: result.sql, message: result.message };
}
