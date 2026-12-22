import { useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { getActiveRole, setActiveRole } from "../api/client";
import TraceWattLogo from "./TraceWattLogo";

const ROUTE_TITLES = {
  "": "AT&C Overview",
  feeders: "Feeder Audit & Ranking",
  hotspots: "Geo Hotspots",
  cases: "Inspection Queue",
  predict: "ML Predictions",
  evaluation: "Model Evaluation",
  quality: "Data Quality",
};

const groups = [
  [
    "ANALYTICS",
    [
      ["", "AT&C Overview", "◫"],
      ["feeders", "Feeder Audit & Ranking", "⑂"],
      ["hotspots", "Geo Hotspots", "◉"],
      ["cases", "Inspection Queue", "▤"],
    ],
  ],
  [
    "ML & GOVERNANCE",
    [
      ["predict", "ML Predictions", "⌁"],
      ["evaluation", "Model Evaluation", "✓"],
      ["quality", "Data Quality", "⚠"],
    ],
  ],
];

export default function Layout() {
  const [open, setOpen] = useState(false);
  const [dark, setDark] = useState(() => localStorage.getItem("theme") !== "light");
  const [role, setRole] = useState(() => getActiveRole());
  const location = useLocation();

  function toggleTheme() {
    setDark(!dark);
    localStorage.setItem("theme", dark ? "light" : "dark");
  }

  function handleRoleChange(nextRole) {
    setRole(nextRole);
    setActiveRole(nextRole);
  }

  return (
    <div className={`app ${dark ? "dark-theme" : ""}`}>
      <a className="skip" href="#content">
        Skip to content
      </a>
      <aside className={`sidebar ${open ? "is-open" : ""}`}>
        <Link className="brand" to="/" aria-label="TraceWatt Home">
          <TraceWattLogo variant="full" size="md" theme={dark ? "dark" : "light"} />
        </Link>
        <div className="workspace-label">
          AT&amp;C &amp; ENFORCEMENT <span>↗</span>
        </div>
        {groups.map(([name, items]) => (
          <div className="nav-group" key={name}>
            <span>{name}</span>
            {items.map(([path, title, icon]) => (
              <NavLink
                end={path === ""}
                key={title}
                to={"/console" + (path ? "/" + path : "")}
                onClick={() => setOpen(false)}
              >
                <i aria-hidden="true">{icon}</i>
                {title}
              </NavLink>
            ))}
          </div>
        ))}
        <div className="sidebar-bottom">
          <span className="dot" /> Human verification before enforcement
          <Link to="/">About TraceWatt ↗</Link>
        </div>
      </aside>
      {open && (
        <button
          className="nav-backdrop"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <div className="app-main">
        <header className="topbar">
          <div>
            <button
              className="mobile-menu"
              aria-label="Toggle navigation"
              aria-expanded={open}
              onClick={() => setOpen(!open)}
            >
              ☰
            </button>
            <span>Mission Console</span>
            <span className="muted">
              {" "}
              / {ROUTE_TITLES[location.pathname.split("/")[2] || ""] || "AT&C Overview"}
            </span>
          </div>
          <div className="actions" style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
            <label style={{ fontSize: "0.8rem", display: "flex", alignItems: "center", gap: "0.35rem" }}>
              <span>Role:</span>
              <select
                value={role}
                onChange={(e) => handleRoleChange(e.target.value)}
                aria-label="Active operational role"
                style={{
                  padding: "3px 8px",
                  borderRadius: "6px",
                  border: "1px solid var(--border)",
                  background: "var(--surface)",
                  color: "inherit",
                }}
              >
                <option value="inspector">inspector</option>
                <option value="supervisor">supervisor</option>
              </select>
            </label>
            <button
              aria-label={dark ? "Use light appearance" : "Use dark appearance"}
              onClick={toggleTheme}
            >
              {dark ? "☀" : "◐"}
            </button>
          </div>
        </header>
        <main id="content" className="content">
          <Outlet context={{ role }} />
        </main>
        <div className="console-footer">
          TRACEWATT / UTILITY OPERATIONS WORKSPACE
          <span>Zero synthetic data · Masked consumer IDs</span>
        </div>
      </div>
    </div>
  );
}
