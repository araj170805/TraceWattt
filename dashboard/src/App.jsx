import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import Landing from "./pages/Landing";
import TraceWattLogo from "./components/TraceWattLogo";

const Ps3Console = lazy(() => import("./pages/Ps3Console"));
const LinemanDashboard = lazy(() => import("./pages/LinemanDashboard"));

function ConsoleRoute({ name, ...props }) {
  return <Ps3Console name={name} {...props} />;
}

export default function App() {
  return (
    <BrowserRouter>
      <Suspense
        fallback={
          <div className="app-loading" role="status" style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: "8px" }}>
            <TraceWattLogo variant="mark" size="sm" />
            <span>Loading workspace…</span>
          </div>
        }
      >
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/lineman" element={<LinemanDashboard />} />
          <Route path="/console" element={<Layout />}>
            <Route index element={<ConsoleRoute name="Overview" />} />
            <Route path="feeders" element={<ConsoleRoute name="Feeders" />} />
            <Route path="hotspots" element={<ConsoleRoute name="Hotspots" />} />
            <Route path="cases" element={<ConsoleRoute name="Cases" />} />
            <Route path="predict" element={<ConsoleRoute name="Predict" />} />
            <Route path="evaluation" element={<ConsoleRoute name="Evaluation" />} />
            <Route path="quality" element={<ConsoleRoute name="Quality" />} />
          </Route>
          {["feeders", "hotspots", "cases", "predict", "evaluation", "quality"].map((path) => (
            <Route key={path} path={"/" + path} element={<Navigate to={"/console/" + path} replace />} />
          ))}
          <Route
            path="*"
            element={
              <div className="empty">
                <h1>Page not found</h1>
                <a href="/console">Return to Mission Console →</a>
              </div>
            }
          />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
