"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { asset, type Manifest } from "@/lib/types";

const DataContext = createContext<{ manifest: Manifest | null; error: string }>(
  { manifest: null, error: "" },
);
export const useData = () => useContext(DataContext);
const navigation = [
  ["/", "Overview", "01"],
  ["/growth/", "Growth", "02"],
  ["/customers/", "Customers", "03"],
  ["/experience/", "Experience", "04"],
  ["/forecast/", "Forecast", "05"],
  ["/logistics/", "Logistics", "06"],
  ["/basket/", "Market basket", "07"],
  ["/anomalies/", "Anomalies", "08"],
  ["/sellers/", "Seller health", "09"],
  ["/quality/", "Data quality", "10"],
];
export function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [error, setError] = useState("");
  const [dark, setDark] = useState(false);
  const [menu, setMenu] = useState(false);
  useEffect(() => {
    const stored = localStorage.getItem("northstar-theme");
    setDark(stored === "dark");
    document.documentElement.dataset.theme =
      stored === "dark" ? "dark" : "light";
    fetch(asset("/data/manifest.json"))
      .then((r) => {
        if (!r.ok)
          throw Error(
            "The warehouse bundle has not been built. Run the pipeline to publish its manifest.",
          );
        return r.json();
      })
      .then(setManifest)
      .catch((e) => setError(String(e.message)));
  }, []);
  useEffect(() => setMenu(false), [pathname]);
  function toggleTheme() {
    const next = !dark;
    setDark(next);
    document.documentElement.dataset.theme = next ? "dark" : "light";
    localStorage.setItem("northstar-theme", next ? "dark" : "light");
  }
  const active = (path: string) =>
    path === "/"
      ? pathname === "/"
      : pathname.replace(/\/$/, "") === path.replace(/\/$/, "");
  return (
    <DataContext.Provider value={{ manifest, error }}>
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <div className="app-shell">
        <aside
          className={`sidebar ${menu ? "is-open" : ""}`}
          aria-label="Main navigation"
        >
          <Link href="/" className="brand">
            <span className="brand-star" aria-hidden="true">
              ✳︎
            </span>
            northstar<span className="brand-period">.</span>
          </Link>
          <p className="brand-caption">THE MARKETPLACE QUESTION BOOK</p>
          <div className="nav-section-label">BUSINESS INTELLIGENCE</div>
          <nav>
            {navigation.map(([path, label, number]) => (
              <Link
                key={path}
                href={path}
                className={`nav-link ${active(path) ? "active" : ""}`}
                aria-current={active(path) ? "page" : undefined}
              >
                <span className="nav-number">{number}</span>
                {label}
                {active(path) && <span className="nav-active-dot" />}
              </Link>
            ))}
          </nav>
          <div className="nav-section-label workspace-label">
            THE ANALYST’S WORKSPACE
          </div>
          <nav className="tools-nav">
            {[
              ["/ask/", "Ask a question", "↗︎"],
              ["/explore/", "SQL explorer", "⌘"],
              ["/notebooks/", "Notebooks", "▤"],
              ["/warehouse/", "Warehouse", "▦"],
              ["/report/", "Executive memo", "↗︎"],
            ].map(([path, label, icon]) => (
              <Link
                key={path}
                href={path}
                className={`nav-link ${active(path) ? "active" : ""}`}
                aria-current={active(path) ? "page" : undefined}
              >
                <span className="tool-icon" aria-hidden="true">
                  {icon}
                </span>
                {label}
              </Link>
            ))}
          </nav>
          <div className="sidebar-foot">
            <span className="source-dot" />{" "}
            {manifest
              ? sourceName(manifest.metadata.backend)
              : "Warehouse loading"}
            <p>One business. Every question.</p>
            <Link href="/quality/">
              View provenance <span aria-hidden="true">↗︎</span>
            </Link>
          </div>
        </aside>
        <div className="main-shell">
          <header className="topbar">
            <button
              className="mobile-menu"
              onClick={() => setMenu(!menu)}
              aria-expanded={menu}
              aria-label="Toggle navigation"
            >
              ☰
            </button>
            <div className="breadcrumb">
              OLIST <span>/</span> MARKETPLACE ANALYTICS
            </div>
            <div className="topbar-actions">
              <span className="as-of">
                Snapshot{" "}
                <strong>
                  {manifest ? dateLabel(manifest.metadata.as_of) : "Loading"}
                </strong>
              </span>
              <button
                className="theme-button"
                onClick={toggleTheme}
                aria-label={
                  dark ? "Switch to light theme" : "Switch to dark theme"
                }
              >
                {dark ? "☀" : "☾"}
              </button>
              <Link href="/report/" className="memo-link">
                Read the memo <span aria-hidden="true">↗︎</span>
              </Link>
            </div>
          </header>
          <main id="main">{children}</main>
          <footer className="page-footer">
            <span>
              <strong>northstar.</strong> From warehouse to decision.
            </span>
            <span>
              {manifest
                ? `${sourceName(manifest.metadata.backend)} · As of ${dateLabel(manifest.metadata.as_of)}`
                : "Building the question book"}
            </span>
            <a href={asset("/sql-check/")}>Test AI-generated SQL ↗︎</a>
            <Link href="/quality/">Data & methodology ↗︎</Link>
          </footer>
        </div>
      </div>
    </DataContext.Provider>
  );
}
export function sourceName(backend: string) {
  return /olist|real/i.test(backend)
    ? "Olist public dataset"
    : "Seeded synthetic dataset";
}
export function dateLabel(date: string) {
  if (!date) return "Not available";
  const value = new Date(date);
  return Number.isNaN(value.valueOf())
    ? date
    : value.toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
        timeZone: "UTC",
      });
}
export function Source({ small = false }: { small?: boolean }) {
  const { manifest } = useData();
  return manifest ? (
    <p className={`source-caption ${small ? "small" : ""}`}>
      {sourceName(manifest.metadata.backend)} <span>·</span> As of{" "}
      {dateLabel(manifest.metadata.as_of)}
    </p>
  ) : null;
}
export function Loading() {
  const { error } = useData();
  return error ? (
    <div className="empty-state">
      <span className="eyebrow">WAREHOUSE UNAVAILABLE</span>
      <h1>The data needs a first run.</h1>
      <p>{error}</p>
      <pre>python -m packages.pipeline all</pre>
      <button onClick={() => location.reload()}>Reload data</button>
    </div>
  ) : (
    <div className="loading-state" role="status" aria-label="Loading warehouse">
      <div className="skeleton skeleton-heading" />
      <div className="skeleton skeleton-line" />
      <div className="skeleton-kpis">
        {[0, 1, 2, 3].map((i) => (
          <div className="skeleton" key={i} />
        ))}
      </div>
      <div className="skeleton skeleton-chart" />
      <span className="sr-only">Loading warehouse results</span>
    </div>
  );
}
