import { useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { api, getActiveRole } from '../api/client';
import { useResource } from '../hooks/useResource';
import TraceWattLogo from '../components/TraceWattLogo';

const ACTIVE_STATUSES = ['Recommended', 'Supervisor Approved', 'Scheduled'];

export default function LinemanDashboard() {
  const casesRes = useResource(useCallback((signal) => api.cases({ limit: 500 }, signal), []), 0);
  const cases = Array.isArray(casesRes.data) ? casesRes.data : [];
  const isLoading = casesRes.loading;
  const error = casesRes.error?.message || null;

  const [filter, setFilter] = useState('Active');
  const [selectedCase, setSelectedCase] = useState(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const [note, setNote] = useState('');
  const [isUpdating, setIsUpdating] = useState(false);
  const [actionError, setActionError] = useState('');
  const [showConfirm, setShowConfirm] = useState(false);

  const handleRowClick = (c) => {
    setSelectedCase(c);
    setIsDrawerOpen(true);
    setNote('');
    setActionError('');
    setShowConfirm(false);
  };

  const handleLogFindings = async () => {
    if (!selectedCase) return;
    setIsUpdating(true);
    setActionError('');
    try {
      await api.updateCaseStatus(selectedCase.id, {
        status: 'Findings',
        note: note || `Field findings logged by ${getActiveRole()}.`,
      });
      setIsDrawerOpen(false);
      casesRes.refresh();
    } catch (err) {
      setActionError(err?.message || 'Failed to log findings. Ensure case status is Scheduled.');
    } finally {
      setIsUpdating(false);
      setShowConfirm(false);
    }
  };

  const filteredCases = cases
    .filter((c) => {
      if (filter === 'Active') return ACTIVE_STATUSES.includes(c.status);
      if (filter === 'Resolved') return !ACTIVE_STATUSES.includes(c.status);
      return true;
    })
    .sort((a, b) => (b.priority || 0) - (a.priority || 0));

  const recommendedCount = cases.filter((c) => c.status === 'Recommended').length;
  const scheduledCount = cases.filter((c) => c.status === 'Scheduled').length;
  const highPriority = cases.filter((c) => ACTIVE_STATUSES.includes(c.status) && c.risk_level === 'High').length;
  const completedCount = cases.filter((c) => !ACTIVE_STATUSES.includes(c.status)).length;

  const getRiskColor = (level) => {
    if (level === 'High') return 'bg-red-100 text-red-800 border-red-200';
    if (level === 'Medium') return 'bg-amber-100 text-amber-800 border-amber-200';
    return 'bg-green-100 text-green-800 border-green-200';
  };

  return (
    <div className="min-h-screen bg-gray-50 font-sans text-gray-900 pb-12">
      <header className="bg-white border-b border-gray-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <TraceWattLogo variant="mark" size="md" theme="light" />
            <div>
              <h1 className="text-lg font-bold leading-tight">FIELD INSPECTOR QUEUE</h1>
              <p className="text-xs text-gray-500 uppercase tracking-wider font-semibold">TraceWatt Field Operations</p>
            </div>
          </div>
          <Link to="/console/cases" className="text-sm text-blue-600 font-medium hover:underline flex items-center gap-1">
            Open Mission Console →
          </Link>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          <div className="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
            <div className="text-xs font-semibold text-gray-500 uppercase mb-1">Recommended</div>
            <div className="text-3xl font-bold font-mono text-blue-600">{isLoading ? '-' : recommendedCount}</div>
          </div>
          <div className="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
            <div className="text-xs font-semibold text-gray-500 uppercase mb-1">High Priority</div>
            <div className="text-3xl font-bold font-mono text-red-600">{isLoading ? '-' : highPriority}</div>
          </div>
          <div className="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
            <div className="text-xs font-semibold text-gray-500 uppercase mb-1">Scheduled</div>
            <div className="text-3xl font-bold font-mono text-amber-600">{isLoading ? '-' : scheduledCount}</div>
          </div>
          <div className="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
            <div className="text-xs font-semibold text-gray-500 uppercase mb-1">Findings / Verified</div>
            <div className="text-3xl font-bold font-mono text-green-600">{isLoading ? '-' : completedCount}</div>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-4 gap-4">
          <h2 className="text-xl font-bold">Section Inspection Queue</h2>
          <div className="flex bg-gray-100 p-1 rounded-md border border-gray-200">
            {['Active', 'Resolved', 'All'].map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setFilter(f)}
                className={`px-4 py-1.5 text-sm font-medium rounded ${filter === f ? 'bg-white shadow text-blue-600' : 'text-gray-600 hover:text-gray-900'}`}
              >
                {f}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded-lg mb-6" role="alert">
            {error}
          </div>
        )}

        {isLoading && !error && (
          <div className="text-center py-12 text-gray-500">Loading inspection cases...</div>
        )}

        {!isLoading && !error && (
          <div className="bg-white border border-gray-200 rounded-lg overflow-hidden shadow-sm">
            {filteredCases.length === 0 ? (
              <div className="text-center py-12 text-gray-500">
                {filter === 'Active' ? 'No active field inspections queued.' : 'No inspection cases found.'}
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse min-w-[760px]">
                  <thead>
                    <tr className="bg-gray-50 text-xs uppercase tracking-wider text-gray-500 border-b border-gray-200">
                      <th className="p-4 font-semibold">Case / Consumer</th>
                      <th className="p-4 font-semibold">Risk</th>
                      <th className="p-4 font-semibold">Category</th>
                      <th className="p-4 font-semibold">Location</th>
                      <th className="p-4 font-semibold">Est. Assessment</th>
                      <th className="p-4 font-semibold">Status</th>
                      <th className="p-4 font-semibold text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {filteredCases.map((c) => (
                      <tr key={c.id} className="hover:bg-blue-50 transition-colors">
                        <td className="p-4">
                          <div className="font-mono font-bold text-gray-900">{c.case_id}</div>
                          <div className="text-xs text-gray-500 font-mono">{c.consumer_id}</div>
                        </td>
                        <td className="p-4">
                          <span className={`px-2.5 py-1 rounded text-xs font-semibold border ${getRiskColor(c.risk_level)}`}>
                            {c.risk_level}
                          </span>
                        </td>
                        <td className="p-4 font-medium text-gray-900">{c.irregularity_category || c.cause}</td>
                        <td className="p-4 text-sm text-gray-600">
                          <div>{c.circle} / {c.division}</div>
                          <div className="text-xs text-gray-500">{c.sub_division} · {c.section}</div>
                        </td>
                        <td className="p-4 font-mono font-medium text-amber-700">
                          ₹{Number(c.estimated_loss || 0).toLocaleString('en-IN')}
                        </td>
                        <td className="p-4 text-sm font-medium text-gray-700">{c.status}</td>
                        <td className="p-4 text-right">
                          <button
                            type="button"
                            onClick={() => handleRowClick(c)}
                            className="text-sm font-semibold text-blue-600 hover:text-blue-800 bg-blue-50 px-3 py-1.5 rounded"
                          >
                            Inspect →
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </main>

      {isDrawerOpen && selectedCase && (
        <div className="fixed inset-0 bg-gray-900/40 z-40 flex justify-end backdrop-blur-sm" onClick={() => setIsDrawerOpen(false)}>
          <div
            className="w-full max-w-xl bg-white h-full shadow-2xl overflow-y-auto border-l border-gray-200"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="bg-gray-50 border-b border-gray-200 p-6 sticky top-0 z-10 flex justify-between items-start">
              <div>
                <h2 className="text-sm font-bold text-gray-500 uppercase tracking-wider mb-1">Field Inspection Dossier</h2>
                <div className="text-2xl font-mono font-bold text-gray-900">{selectedCase.case_id}</div>
                <div className="text-xs font-mono text-gray-500 mt-1">Masked Consumer: {selectedCase.consumer_id}</div>
                <div className="mt-2 flex gap-2">
                  <span className={`px-2.5 py-1 rounded text-xs font-semibold border ${getRiskColor(selectedCase.risk_level)}`}>
                    {selectedCase.risk_level} Risk
                  </span>
                  <span className="px-2.5 py-1 rounded text-xs font-semibold border bg-gray-100 text-gray-700 border-gray-200">
                    Status: {selectedCase.status}
                  </span>
                </div>
              </div>
              <button
                type="button"
                aria-label="Close dossier"
                onClick={() => setIsDrawerOpen(false)}
                className="text-gray-500 hover:text-gray-800 bg-gray-200 hover:bg-gray-300 rounded-full w-8 h-8 flex items-center justify-center font-bold"
              >
                ✕
              </button>
            </div>

            <div className="p-6 space-y-6">
              <section>
                <h3 className="text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Administrative Hierarchy</h3>
                <div className="bg-gray-50 rounded-lg p-4 border border-gray-200 text-sm space-y-1">
                  <div><strong>Circle:</strong> {selectedCase.circle || 'Unknown'}</div>
                  <div><strong>Division:</strong> {selectedCase.division || 'Unknown'}</div>
                  <div><strong>Sub-division:</strong> {selectedCase.sub_division || 'Unknown'}</div>
                  <div><strong>Section:</strong> {selectedCase.section || 'Unknown'}</div>
                </div>
              </section>

              <section>
                <h3 className="text-xs font-bold text-blue-600 uppercase tracking-wider mb-2">Recommended Action</h3>
                <div className="bg-blue-50 text-blue-900 p-4 rounded-lg border border-blue-100 text-sm">
                  {selectedCase.recommended_action || 'Verify site irregularity before supervisor review. No automatic penalties.'}
                </div>
              </section>

              {actionError && (
                <div className="bg-red-50 border border-red-200 text-red-700 p-3 rounded text-sm" role="alert">
                  {actionError}
                </div>
              )}

              {selectedCase.status === 'Scheduled' ? (
                <section className="bg-white border border-gray-200 p-5 rounded-lg shadow-sm">
                  <h3 className="text-base font-bold text-gray-900 mb-3">Log Field Findings</h3>
                  <textarea
                    className="w-full border border-gray-300 rounded-md p-3 text-sm mb-4"
                    rows="3"
                    placeholder="Record site inspection findings..."
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    disabled={isUpdating}
                  />
                  {!showConfirm ? (
                    <button
                      type="button"
                      onClick={() => setShowConfirm(true)}
                      className="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-2.5 px-4 rounded-md"
                    >
                      Submit Field Findings
                    </button>
                  ) : (
                    <div className="bg-amber-50 border border-amber-200 p-4 rounded-md">
                      <p className="text-sm text-amber-900 font-medium mb-3">
                        Move this case to Findings for supervisor verification?
                      </p>
                      <div className="flex gap-3">
                        <button
                          type="button"
                          onClick={handleLogFindings}
                          disabled={isUpdating}
                          className="flex-1 bg-amber-600 hover:bg-amber-700 text-white font-bold py-2 px-4 rounded disabled:opacity-50"
                        >
                          {isUpdating ? 'Submitting...' : 'Confirm Findings'}
                        </button>
                        <button
                          type="button"
                          onClick={() => setShowConfirm(false)}
                          disabled={isUpdating}
                          className="flex-1 bg-white border border-gray-300 text-gray-700 font-bold py-2 px-4 rounded"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  )}
                </section>
              ) : (
                <div className="bg-gray-50 border border-gray-200 p-4 rounded-lg text-sm text-gray-600">
                  Current status: <strong>{selectedCase.status}</strong>. Field findings can be submitted once a supervisor approves and schedules this inspection.
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
