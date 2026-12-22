import { useCallback, useState } from "react";
import { useOutletContext } from "react-router-dom";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { useResource } from "../hooks/useResource";
import { PageHead, Panel, Stat, Resource, Empty, Badge } from "../components/UI";

const STATUS_TRANSITIONS = {
  Recommended: ["Supervisor Approved", "Dismissed"],
  "Supervisor Approved": ["Scheduled", "Dismissed"],
  Scheduled: ["Findings", "Dismissed"],
  Findings: ["Verified", "Dismissed"],
  Verified: [],
  Dismissed: [],
};

const SUPERVISOR_ONLY_STATUSES = new Set(["Supervisor Approved", "Verified", "Dismissed"]);

function fmtInr(v) {
  return `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
}

function ShapList({ items = [], valueKey = "shap_value" }) {
  if (!items || !items.length) return <p className="muted">No SHAP drivers available.</p>;
  return (
    <ul style={{ margin: 0, paddingLeft: "18px", fontSize: "13px" }}>
      {items.map((d, idx) => (
        <li key={`${d.feature}-${idx}`}>
          <strong>{d.feature}</strong>: {Number(d[valueKey] ?? d.mean_abs_shap ?? d.importance ?? 0).toFixed(4)}
        </li>
      ))}
    </ul>
  );
}

function OverviewPage() {
  const [month, setMonth] = useState("All");
  const [circle, setCircle] = useState("All");

  const overviewRes = useResource(
    useCallback((signal) => api.atcOverview({ month, circle }, signal), [month, circle]),
  );
  const rankingRes = useResource(
    useCallback((signal) => api.feedersRanking({ month, circle, limit: 15 }, signal), [month, circle]),
  );

  return (
    <div className="stack">
      <PageHead
        eyebrow="AT&C COMMAND CENTER"
        title="AT&C Loss & Feeder Energy Overview"
        description="Billing Efficiency = billed / input · Collection Efficiency = min(collected / billed, 1.0) · AT&C % = (1 - BE × CE) × 100"
      >
        <a className="button secondary" href={api.exportFeedersCsvUrl({ month, circle })}>
          Export Audit CSV
        </a>
      </PageHead>

      <Resource resource={overviewRes} allowEmpty>
        {(ov) => (
          <>
            <div className="ps3-filters">
              <label>
                Month:{" "}
                <select value={month} onChange={(e) => setMonth(e.target.value)}>
                  <option value="All">All</option>
                  {(ov.months || []).map((m) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
              </label>
              <label>
                Circle:{" "}
                <select value={circle} onChange={(e) => setCircle(e.target.value)}>
                  <option value="All">All</option>
                  {(ov.circles || []).map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </label>
            </div>

            <div className="stats">
              <Stat label="Active Feeders" value={ov.feeder_count} note={`${ov.record_count} monthly records`} />
              <Stat
                label="Billing Efficiency"
                value={`${(Number(ov.billing_efficiency || 0) * 100).toFixed(2)}%`}
                note={`${Number(ov.total_billed_energy || 0).toLocaleString()} / ${Number(ov.total_input_energy || 0).toLocaleString()} kWh`}
              />
              <Stat
                label="Collection Efficiency"
                value={`${(Number(ov.collection_efficiency || 0) * 100).toFixed(2)}%`}
                note="Capped at 100% statutory limit"
              />
              <Stat
                label="AT&C Loss (%)"
                value={`${Number(ov.atc_loss_pct || 0).toFixed(2)}%`}
                note={`Expected loss: ${fmtInr(ov.total_expected_rupee_loss)}`}
              />
            </div>
          </>
        )}
      </Resource>

      <Panel title="Top Feeders Ranked by Expected Rupee Loss">
        <Resource resource={rankingRes} empty="No feeder energy records ingested yet.">
          {(rows) => (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Feeder ID</th>
                    <th>Circle / Division</th>
                    <th>BE %</th>
                    <th>CE %</th>
                    <th>AT&amp;C Loss %</th>
                    <th>Expected Loss</th>
                    <th>Band</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.feeder_id}>
                      <td>#{r.rank}</td>
                      <td><strong>{r.feeder_id}</strong></td>
                      <td>{r.circle} / {r.division}</td>
                      <td>{(r.billing_efficiency * 100).toFixed(1)}%</td>
                      <td>{(r.collection_efficiency * 100).toFixed(1)}%</td>
                      <td>{r.atc_loss_pct.toFixed(2)}%</td>
                      <td>{fmtInr(r.expected_rupee_loss)}</td>
                      <td><Badge>{r.loss_band}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Resource>
      </Panel>
    </div>
  );
}

function FeedersPage() {
  const [month, setMonth] = useState("All");
  const [circle, setCircle] = useState("All");
  const [lossBand, setLossBand] = useState("All");
  const [selectedFeeder, setSelectedFeeder] = useState(null);

  const overviewRes = useResource(useCallback((signal) => api.atcOverview({}, signal), []));
  const auditRes = useResource(
    useCallback(
      (signal) => api.feedersAudit({ month, circle, loss_band: lossBand, limit: 250 }, signal),
      [month, circle, lossBand],
    ),
  );
  const seriesRes = useResource(
    useCallback(
      (signal) => (selectedFeeder ? api.feederMonthly(selectedFeeder, signal) : Promise.resolve([])),
      [selectedFeeder],
    ),
  );

  return (
    <div className="stack">
      <PageHead
        eyebrow="FEEDER ENERGY AUDIT"
        title="Feeder Audit Table & Monthly Trajectory"
        description="Filterable by month, circle, and AT&C loss band. Select any feeder ID to inspect its monthly chart."
      >
        <a className="button secondary" href={api.exportFeedersCsvUrl({ month, circle, loss_band: lossBand })}>
          Download Audit CSV
        </a>
      </PageHead>

      <div className="ps3-filters">
        <label>
          Month:{" "}
          <select value={month} onChange={(e) => setMonth(e.target.value)}>
            <option value="All">All</option>
            {(overviewRes.data?.months || []).map((m) => (
              <option key={m} value={m}>{m}</option>
            ))}
          </select>
        </label>
        <label>
          Circle:{" "}
          <select value={circle} onChange={(e) => setCircle(e.target.value)}>
            <option value="All">All</option>
            {(overviewRes.data?.circles || []).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </label>
        <label>
          Loss Band:{" "}
          <select value={lossBand} onChange={(e) => setLossBand(e.target.value)}>
            <option value="All">All</option>
            <option value="Critical (>=40%)">Critical (&gt;=40%)</option>
            <option value="High (25-40%)">High (25-40%)</option>
            <option value="Moderate (15-25%)">Moderate (15-25%)</option>
            <option value="Low (&lt;15%)">Low (&lt;15%)</option>
          </select>
        </label>
      </div>

      {selectedFeeder && (
        <Panel
          title={`Monthly AT&C Chart: ${selectedFeeder}`}
          aside={<button type="button" className="button secondary" onClick={() => setSelectedFeeder(null)}>Close</button>}
        >
          <Resource resource={seriesRes} empty="No monthly history for this feeder.">
            {(pts) => (
              <div style={{ width: "100%", height: 260 }}>
                <ResponsiveContainer>
                  <LineChart data={pts}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="month" />
                    <YAxis yAxisId="left" />
                    <YAxis yAxisId="right" orientation="right" />
                    <Tooltip />
                    <Line yAxisId="left" type="monotone" dataKey="input_energy" stroke="#3b82f6" name="Input kWh" />
                    <Line yAxisId="left" type="monotone" dataKey="billed_energy" stroke="#10b981" name="Billed kWh" />
                    <Line yAxisId="right" type="monotone" dataKey="atc_loss_pct" stroke="#ef4444" name="AT&C Loss %" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </Resource>
        </Panel>
      )}

      <Panel title="Feeder Monthly Energy Audit">
        <Resource resource={auditRes} empty="No feeder audit rows available. Ingest feeder_energy_monthly CSV first.">
          {(rows) => (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Feeder ID</th>
                    <th>Month</th>
                    <th>Circle / Division</th>
                    <th>Input kWh</th>
                    <th>Billed kWh</th>
                    <th>Billed ₹</th>
                    <th>Collected ₹</th>
                    <th>AT&amp;C %</th>
                    <th>Expected Loss</th>
                    <th>Band</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={`${r.feeder_id}-${r.month}-${r.id}`}>
                      <td>
                        <button
                          type="button"
                          className="row-btn"
                          onClick={() => setSelectedFeeder(r.feeder_id)}
                        >
                          {r.feeder_id}
                        </button>
                      </td>
                      <td>{r.month}</td>
                      <td>{r.circle} / {r.division}</td>
                      <td>{r.input_energy.toLocaleString()}</td>
                      <td>{r.billed_energy.toLocaleString()}</td>
                      <td>{fmtInr(r.billed_amount)}</td>
                      <td>{fmtInr(r.collected_amount)}</td>
                      <td>{r.atc_loss_pct.toFixed(2)}%</td>
                      <td>{fmtInr(r.expected_rupee_loss)}</td>
                      <td><Badge>{r.loss_band}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Resource>
      </Panel>
    </div>
  );
}

function HotspotsPage() {
  const [circle, setCircle] = useState(null);
  const [division, setDivision] = useState(null);
  const [subDivision, setSubDivision] = useState(null);

  const hotspotRes = useResource(
    useCallback(
      (signal) => api.hotspots({ circle, division, sub_division: subDivision }, signal),
      [circle, division, subDivision],
    ),
  );

  function drillInto(level, name) {
    if (level === "circle") {
      setCircle(name);
      setDivision(null);
      setSubDivision(null);
    } else if (level === "division") {
      setDivision(name);
      setSubDivision(null);
    } else if (level === "sub_division") {
      setSubDivision(name);
    }
  }

  return (
    <div className="stack">
      <PageHead
        eyebrow="GEO HOTSPOT INTELLIGENCE"
        title="Circle → Division → Sub-division → Section Drill-Down"
        description="Disconnected from feeder_energy_monthly. Shows inspection counts, irregularity category share, and total assessment."
      />

      <div className="ps3-filters">
        <button type="button" className="button secondary" onClick={() => { setCircle(null); setDivision(null); setSubDivision(null); }}>
          All Circles
        </button>
        {circle && (
          <>
            <span>→</span>
            <button type="button" className="button secondary" onClick={() => { setDivision(null); setSubDivision(null); }}>{circle}</button>
          </>
        )}
        {division && (
          <>
            <span>→</span>
            <button type="button" className="button secondary" onClick={() => setSubDivision(null)}>{division}</button>
          </>
        )}
        {subDivision && (
          <>
            <span>→</span>
            <span><strong>{subDivision}</strong></span>
          </>
        )}
      </div>

      <Resource resource={hotspotRes} allowEmpty>
        {(data) => {
          if (!data.items || data.items.length === 0) {
            return <Empty title="No enforcement inspection records ingested yet." />;
          }
          return (
            <>
              <div className="stats">
                <Stat label="Current Level" value={data.level} note="Select a name below to drill down" />
                <Stat label="Total Inspections" value={data.total_inspections} />
                <Stat label="Total Assessment" value={fmtInr(data.total_assessment)} />
                <Stat label="Groups Shown" value={data.items.length} />
              </div>

              <Panel title={`Breakdown by ${data.level}`}>
                <div style={{ width: "100%", height: 240, marginBottom: "1rem" }}>
                  <ResponsiveContainer>
                    <BarChart data={data.items.slice(0, 12)}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="name" />
                      <YAxis />
                      <Tooltip />
                      <Bar dataKey="total_assessment" fill="#f59e0b" name="Total Assessment (₹)" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>{data.level}</th>
                        <th>Inspections</th>
                        <th>Total Assessment</th>
                        <th>Avg Assessment</th>
                        <th>Top Irregularity</th>
                        <th>Category Share</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.items.map((item) => (
                        <tr key={item.name}>
                          <td>
                            {data.level !== "section" ? (
                              <button
                                type="button"
                                className="row-btn"
                                onClick={() => drillInto(data.level, item.name)}
                              >
                                {item.name}
                              </button>
                            ) : (
                              <strong>{item.name}</strong>
                            )}
                          </td>
                          <td>{item.inspection_count.toLocaleString()}</td>
                          <td>{fmtInr(item.total_assessment)}</td>
                          <td>{fmtInr(item.avg_assessment)}</td>
                          <td>{item.top_category || "—"}</td>
                          <td>
                            {(item.category_share || []).slice(0, 3).map((c) => `${c.category} (${c.share_pct}%)`).join(", ")}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Panel>
            </>
          );
        }}
      </Resource>
    </div>
  );
}

function CasesPage() {
  const { role } = useOutletContext() || { role: "inspector" };
  const [statusFilter, setStatusFilter] = useState("All");
  const [actionMsg, setActionMsg] = useState("");

  const groupsRes = useResource(
    useCallback((signal) => api.casesGroupedBySection({ status: statusFilter }, signal), [statusFilter]),
  );

  async function handleTransition(caseId, nextStatus) {
    setActionMsg("");
    try {
      await api.updateCaseStatus(caseId, { status: nextStatus, note: `Updated by ${role}` });
      setActionMsg(`Case #${caseId} moved to ${nextStatus}.`);
      groupsRes.refresh();
    } catch (err) {
      setActionMsg(`Blocked: ${err.message}`);
    }
  }

  return (
    <div className="stack">
      <PageHead
        eyebrow="FIELD INSPECTION & HUMAN VERIFICATION GATE"
        title="Section-Grouped Inspection Queue"
        description="Status flow: Recommended → Supervisor Approved → Scheduled → Findings → Verified / Dismissed. No automatic penalties."
      >
        <a className="button secondary" href={api.exportInspectionsCsvUrl({ status: statusFilter })}>
          Export Inspections CSV
        </a>
      </PageHead>

      <div className="ps3-filters">
        <label>
          Status Filter:{" "}
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="All">All</option>
            {Object.keys(STATUS_TRANSITIONS).map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </label>
        <span>Active Role: <strong>{role}</strong></span>
        {actionMsg && <span className="badge" role="status">{actionMsg}</span>}
      </div>

      <Resource resource={groupsRes} empty="No inspection queue items available yet.">
        {(groups) => (
          <div className="stack">
            {groups.map((grp) => (
              <Panel
                key={grp.section}
                title={`Section: ${grp.section} (${grp.count} cases)`}
                aside={<span>Expected Loss: {fmtInr(grp.total_estimated_loss)}</span>}
              >
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Case</th>
                        <th>Masked Consumer</th>
                        <th>Category</th>
                        <th>Status</th>
                        <th>Expected Loss</th>
                        <th>Verified By</th>
                        <th>Next Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {grp.items.map((c) => {
                        const nextOpts = STATUS_TRANSITIONS[c.status] || [];
                        return (
                          <tr key={c.id}>
                            <td>{c.case_id}</td>
                            <td><code>{c.consumer_id}</code></td>
                            <td>{c.irregularity_category}</td>
                            <td><Badge>{c.status}</Badge></td>
                            <td>{fmtInr(c.estimated_loss)}</td>
                            <td>{c.verified_by || "Pending"}</td>
                            <td>
                              <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                                {nextOpts.map((nx) => {
                                  const needsSupervisor = SUPERVISOR_ONLY_STATUSES.has(nx) && role !== "supervisor";
                                  return (
                                    <button
                                      key={nx}
                                      type="button"
                                      className="button secondary"
                                      disabled={needsSupervisor}
                                      title={needsSupervisor ? "Switch Role to supervisor in the top bar to perform this action" : `Move case to ${nx}`}
                                      onClick={() => handleTransition(c.id, nx)}
                                    >
                                      → {nx}
                                    </button>
                                  );
                                })}
                                {nextOpts.length === 0 && <span className="muted">Final</span>}
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </Panel>
            ))}
          </div>
        )}
      </Resource>
    </div>
  );
}

function PredictPage() {
  const [fInput, setFInput] = useState({ input_energy: 50000, month: "2026-06", circle: "Central", division: "Div-1" });
  const [fLoading, setFLoading] = useState(false);
  const [fError, setFError] = useState("");
  const [fResult, setFResult] = useState(null);

  const [iInput, setIInput] = useState({ circle: "Central", division: "Div-1", sub_division: "Sub-1", section: "Sec-A", inspection_date: "2026-06-15" });
  const [iLoading, setILoading] = useState(false);
  const [iError, setIError] = useState("");
  const [iResult, setIResult] = useState(null);
  const [aResult, setAResult] = useState(null);

  async function runFeederPredict(e) {
    e.preventDefault();
    setFLoading(true);
    setFError("");
    try {
      const res = await api.predictFeeder({ ...fInput, input_energy: Number(fInput.input_energy) });
      setFResult(res);
    } catch (err) {
      setFError(err?.message || "Feeder prediction failed.");
    } finally {
      setFLoading(false);
    }
  }

  async function runInspPredict(e) {
    e.preventDefault();
    setILoading(true);
    setIError("");
    try {
      const [ir, asmt] = await Promise.all([
        api.predictIrregularity(iInput),
        api.predictAssessment(iInput),
      ]);
      setIResult(ir);
      setAResult(asmt);
    } catch (err) {
      setIError(err?.message || "Inspection prediction failed.");
    } finally {
      setILoading(false);
    }
  }

  return (
    <div className="stack">
      <PageHead
        eyebrow="EXPLAINABLE ML PREDICTIONS"
        title="Feeder & Inspection Predictions (SHAP-Backed)"
        description="Predicts unseen feeder energy/revenue and conditional irregularity category + P10/P50/P90 assessment."
      />

      <Panel title="1. Unseen Feeder Billed Energy / Amount / Collected Amount">
        <form onSubmit={runFeederPredict} className="ps3-form">
          <label>Input Energy (kWh) <input type="number" min="0" value={fInput.input_energy} onChange={(e) => setFInput({ ...fInput, input_energy: e.target.value })} /></label>
          <label>Month <input value={fInput.month} onChange={(e) => setFInput({ ...fInput, month: e.target.value })} /></label>
          <label>Circle <input value={fInput.circle} onChange={(e) => setFInput({ ...fInput, circle: e.target.value })} /></label>
          <label>Division <input value={fInput.division} onChange={(e) => setFInput({ ...fInput, division: e.target.value })} /></label>
          <button type="submit" className="button primary" disabled={fLoading}>
            {fLoading ? "Predicting…" : "Predict Feeder"}
          </button>
        </form>
        {fError && <div className="error" role="alert" style={{ marginTop: "0.75rem" }}>{fError}</div>}
        {fResult && fResult.status !== "ready" && (
          <p className="notice" style={{ marginTop: "0.75rem" }}>{fResult.message}</p>
        )}
        {fResult && fResult.status === "ready" && (
          <div className="ps3-card-grid">
            <div className="ps3-mini-card">
              <h3>Predicted Energy &amp; Revenue</h3>
              <p><strong>Billed Energy:</strong> {Number(fResult.predictions?.billed_energy || 0).toLocaleString()} kWh</p>
              <p><strong>Billed Amount:</strong> {fmtInr(fResult.predictions?.billed_amount)}</p>
              <p><strong>Collected Amount:</strong> {fmtInr(fResult.predictions?.collected_amount)}</p>
            </div>
            <div className="ps3-mini-card">
              <h3>Derived AT&amp;C Metrics</h3>
              <p><strong>Billing Efficiency:</strong> {(Number(fResult.predictions?.billing_efficiency || 0) * 100).toFixed(2)}%</p>
              <p><strong>Collection Efficiency:</strong> {(Number(fResult.predictions?.collection_efficiency || 0) * 100).toFixed(2)}%</p>
              <p><strong>AT&amp;C Loss:</strong> {Number(fResult.predictions?.atc_loss_pct || 0).toFixed(2)}% ({fResult.predictions?.loss_band})</p>
            </div>
            <div className="ps3-mini-card">
              <h3>Top-5 SHAP Drivers (Billed Energy)</h3>
              <ShapList items={fResult.shap_top5?.billed_energy} />
            </div>
          </div>
        )}
      </Panel>

      <Panel title="2. Irregularity Category & Assessment Quantiles (P10 / P50 / P90)">
        <form onSubmit={runInspPredict} className="ps3-form">
          <label>Circle <input value={iInput.circle} onChange={(e) => setIInput({ ...iInput, circle: e.target.value })} /></label>
          <label>Division <input value={iInput.division} onChange={(e) => setIInput({ ...iInput, division: e.target.value })} /></label>
          <label>Sub-division <input value={iInput.sub_division} onChange={(e) => setIInput({ ...iInput, sub_division: e.target.value })} /></label>
          <label>Section <input value={iInput.section} onChange={(e) => setIInput({ ...iInput, section: e.target.value })} /></label>
          <label>Date <input type="date" value={iInput.inspection_date} onChange={(e) => setIInput({ ...iInput, inspection_date: e.target.value })} /></label>
          <button type="submit" className="button primary" disabled={iLoading}>
            {iLoading ? "Predicting…" : "Predict Inspection"}
          </button>
        </form>
        {iError && <div className="error" role="alert" style={{ marginTop: "0.75rem" }}>{iError}</div>}
        {(iResult || aResult) && (iResult?.status !== "ready" || aResult?.status !== "ready") && (
          <p className="notice" style={{ marginTop: "0.75rem" }}>{iResult?.message || aResult?.message}</p>
        )}
        {iResult?.status === "ready" && aResult?.status === "ready" && (
          <div className="ps3-card-grid">
            <div className="ps3-mini-card">
              <h3>Irregularity Category</h3>
              <p><strong>Predicted:</strong> {iResult.predicted_category} ({(Number(iResult.confidence || 0) * 100).toFixed(1)}%)</p>
              <p className="muted" style={{ fontSize: "12px" }}>{iResult.framing_note}</p>
              <ul style={{ margin: "6px 0 0", paddingLeft: "18px", fontSize: "13px" }}>
                {(iResult.top_categories || []).slice(0, 3).map((c) => (
                  <li key={c.category}>{c.category}: {(c.probability * 100).toFixed(1)}%</li>
                ))}
              </ul>
            </div>
            <div className="ps3-mini-card">
              <h3>Assessment Quantiles (INR)</h3>
              <p><strong>P10 (Conservative):</strong> {fmtInr(aResult.assessment_p10_inr)}</p>
              <p><strong>P50 (Median):</strong> {fmtInr(aResult.assessment_p50_inr)}</p>
              <p><strong>P90 (Upper):</strong> {fmtInr(aResult.assessment_p90_inr)}</p>
            </div>
            <div className="ps3-mini-card">
              <h3>Top-5 SHAP Drivers (Irregularity)</h3>
              <ShapList items={iResult.shap_top5} />
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}

function EvaluationPage() {
  const evalRes = useResource(useCallback((signal) => api.evaluation(signal), []));

  return (
    <div className="stack">
      <PageHead
        eyebrow="HONEST MODEL EVALUATION"
        title="70/15/15 Group-Split Model Evaluation"
        description="Live evaluation metrics from trained models on unseen 70/15/15 splits, compared against simple baselines."
      />
      <Resource resource={evalRes} allowEmpty>
        {(data) => {
          if (data.status !== "ready") {
            return (
              <Panel title={`Model Status: ${data.status || "in progress"}`}>
                <p>{data.message}</p>
              </Panel>
            );
          }
          const feederEntries = Object.entries(data.feeder_models || {});
          const clf = data.inspection_models?.irregularity_classifier;
          const asmt = data.inspection_models?.assessment_quantile_models;

          return (
            <div className="stack">
              <Panel title="Methodology">
                <p>{data.methodology}</p>
                <p className="muted">Generated at: {data.generated_at}</p>
              </Panel>

              <Panel title="Feeder Models vs Train-Mean Baselines (Test Split)">
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Target</th>
                        <th>Test MAE</th>
                        <th>Test RMSE</th>
                        <th>Test R²</th>
                        <th>Test WAPE</th>
                        <th>Baseline Test WAPE</th>
                        <th>Top SHAP Driver</th>
                      </tr>
                    </thead>
                    <tbody>
                      {feederEntries.map(([name, m]) => (
                        <tr key={name}>
                          <td><strong>{name}</strong></td>
                          <td>{Number(m.test?.mae || 0).toLocaleString()}</td>
                          <td>{Number(m.test?.rmse || 0).toLocaleString()}</td>
                          <td>{m.test?.r2}</td>
                          <td>{m.test?.wape}</td>
                          <td>{m.baseline?.test?.wape}</td>
                          <td>{m.shap_top5?.[0]?.feature || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Panel>

              {clf && (
                <Panel title="Irregularity Classifier (Conditional on Inspection)">
                  <p className="muted">{clf.framing}</p>
                  <div className="stats">
                    <Stat label="Val Macro-F1" value={clf.val?.macro_f1} />
                    <Stat label="Test Macro-F1" value={clf.test?.macro_f1} />
                    <Stat label="Val Top-3 Recall" value={clf.val?.top3_recall} />
                    <Stat label="Test Top-3 Recall" value={clf.test?.top3_recall} />
                  </div>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Category</th>
                          <th>Precision</th>
                          <th>Recall</th>
                          <th>F1</th>
                          <th>Test Support</th>
                          <th>Support Flag</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(clf.per_class_test || []).map((row) => (
                          <tr key={row.category}>
                            <td><strong>{row.category}</strong></td>
                            <td>{row.precision}</td>
                            <td>{row.recall}</td>
                            <td>{row.f1}</td>
                            <td>{row.support}</td>
                            <td>{row.low_support_flag ? <Badge>Low Support</Badge> : "OK"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Panel>
              )}

              {asmt && (
                <Panel title="Assessment Quantile Models (P50 vs Train-Median Baseline)">
                  <div className="stats">
                    <Stat label="Test P50 MAE" value={fmtInr(asmt.test_p50?.mae)} />
                    <Stat label="Baseline MAE" value={fmtInr(asmt.baseline?.test?.mae)} note={asmt.baseline?.name} />
                    <Stat label="Test P50 WAPE" value={asmt.test_p50?.wape} />
                    <Stat label="Test P50 R²" value={asmt.test_p50?.r2} />
                  </div>
                </Panel>
              )}
            </div>
          );
        }}
      </Resource>
    </div>
  );
}

function QualityPage() {
  const qRes = useResource(useCallback((signal) => api.dataQuality(signal), []));
  return (
    <div className="stack">
      <PageHead
        eyebrow="DATA INTEGRITY LOG"
        title="Ingestion Data Quality Issues"
        description="Nulls, negatives, and duplicates flagged during CSV ingestion instead of being silently dropped."
      />
      <Resource resource={qRes} allowEmpty>
        {(data) => (
          <Panel title={`Total Flagged Issues: ${data.total_issues ?? 0}`}>
            {(!data.recent || data.recent.length === 0) ? (
              <Empty title="No data quality issues logged yet." />
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Dataset</th>
                      <th>Row</th>
                      <th>Key</th>
                      <th>Issue Type</th>
                      <th>Column</th>
                      <th>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.recent.map((r) => (
                      <tr key={r.id}>
                        <td>{r.dataset}</td>
                        <td>{r.row_index}</td>
                        <td>{r.record_key}</td>
                        <td><Badge>{r.issue_type}</Badge></td>
                        <td>{r.column_name}</td>
                        <td>{r.details}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        )}
      </Resource>
    </div>
  );
}

export default function Ps3Console({ name = "Overview" }) {
  if (name === "Feeders") return <FeedersPage />;
  if (name === "Hotspots") return <HotspotsPage />;
  if (name === "Cases") return <CasesPage />;
  if (name === "Predict") return <PredictPage />;
  if (name === "Evaluation") return <EvaluationPage />;
  if (name === "Quality") return <QualityPage />;
  return <OverviewPage />;
}
