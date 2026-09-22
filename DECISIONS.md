# Decisions

## 2026-09-22: Separate repository

The supplied workspace already held other portfolio projects and uncommitted work.
Northstar therefore lives in an independent child repository. Reusing the current
root as the new product would have overwritten unrelated Pricepoint work.

## 2026-09-22: Real data before the fallback

The public Kaggle download succeeded without an account token. The canonical bundle
uses Olist; the seeded generator remains the independent CI input. A synthetic build
is useful for defect injection but cannot establish marketplace findings.

## 2026-09-22: Reverse unconstrained dependency selection

The first dependency solve selected an old llvmlite build incompatible with the
requested Python runtime. Explicit compatible SHAP, Numba and llvmlite ranges replaced
that unconstrained solve. The resulting lockfile installs on Windows and in Linux.

## 2026-09-22: Govern outcomes before metrics

The warehouse carries separate delivery, review and repeat-observation flags. Removing
recent purchases from the warehouse would hide the boundary that the project exists
to explain. Every outcome-based metric instead applies its own calendar rule.

## 2026-09-22: Source reconstruction for reconciliation

Rechecking an exported sum against the same SQL view would grade the implementation
against itself. The reconciliation path reconstructs source facts independently and
checks each aggregate grain. It caught a datetime precision mismatch during the build.

## 2026-09-22: Reverse the GitHub authentication assumption

GitHub CLI initially reported no signed-in host. The operating system credential
manager already held the user's working GitHub authorization. Publishing can use that
credential in memory rather than asking the user to sign in again or storing another
token in the project.

## 2026-09-22: Strict read-only assistant

A generated SELECT is not inherently safe in DuckDB because functions can read files
or external systems. AST table and function allow lists precede execution in a
read-only connection with external access disabled. SQL remains visible to the user.

## 2026-09-22: Measure the grammar independently

Expected assistant results come from authored fact-grain queries, not from the parser's
own output. Refusal categories are scored separately. An early test found that sqlglot
represents Boolean AND as a function node; allowing this logical operator fixed valid
late-rate queries without permitting external functions.

## 2026-09-22: Keep failed model gates visible

Model quality is allowed to disappoint. The published forecast retains its measured
undercoverage, and a classifier that misses a promotion threshold remains in evaluation.
The operations memo recommends a randomized pilot using descriptive evidence; it does
not quietly promote the candidate to make the portfolio look complete.

## 2026-09-22: Workbook formulas with independent recalculation

The summary cells refer to the monthly source sheet, with matching numerators and
denominators for rates. A disposable LibreOffice conversion checks calculated values
against DuckDB and tests an input change. Formula strings alone would not prove that
the workbook calculates correctly in a spreadsheet application.

## 2026-09-22: Provider costs constrain API publication

The specification requires zero ongoing cost. Current Fly billing documentation says
new organizations pay for resources; a trial is not a permanent free allowance. The
API container and deployment settings can be verified locally, while remote API
publication requires an existing compatible allowance and provider credentials.
The static site continues to query its bundled warehouse without that service.

## 2026-09-22: Retain the fixed palette and disclose its limits

The requested colors meet the explicitly specified contrast and perceptual-separation
checks. An older lightness-or-chroma heuristic reports additional advisory failures.
Those diagnostics remain visible. Mark patterns, labels and table views carry the
same information as color, and no report claims that every inherited heuristic passed.
