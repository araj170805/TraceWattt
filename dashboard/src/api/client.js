import axios from "axios";

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api",
  timeout: 12000,
});

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export function getActiveRole() {
  return localStorage.getItem("tracewatt_role") || "inspector";
}

export function setActiveRole(role) {
  localStorage.setItem("tracewatt_role", role);
}

export async function request(path, options = {}) {
  try {
    const headers = {
      ...(options.headers || {}),
      "X-Role": getActiveRole(),
    };
    const response = await apiClient({ url: path, ...options, headers });
    if (options.responseType !== "blob" && typeof response.data === "string") {
      throw new ApiError(
        "The backend returned an unexpected response. Check the API URL and reverse proxy.",
        response.status,
      );
    }
    return response.data;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (axios.isCancel(error)) throw error;
    const status = error.response?.status;
    const detail = error.response?.data?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : status === 422 && Array.isArray(detail)
          ? detail.map((x) => `${x.loc?.slice(1).join(".")}: ${x.msg}`).join("; ")
          : status >= 500
            ? "The backend could not complete this request. Please retry."
            : !status
              ? "Unable to connect to TraceWatt backend."
              : `Request failed (${status}).`;
    throw new ApiError(message, status);
  }
}

export const apiBaseUrl = import.meta.env.VITE_API_URL || "/api";

export const api = {
  health: (signal) => request("/health", { signal }),
  atcOverview: (params = {}, signal) => request("/feeders/overview", { params, signal }),
  feedersAudit: (params = {}, signal) => request("/feeders", { params, signal }),
  feedersRanking: (params = {}, signal) => request("/feeders/ranking", { params, signal }),
  feederMonthly: (feederId, signal) =>
    request(`/feeders/${encodeURIComponent(feederId)}/monthly`, { signal }),
  hotspots: (params = {}, signal) => request("/hotspots", { params, signal }),
  cases: (params = {}, signal) => request("/cases", { params, signal }),
  casesGroupedBySection: (params = {}, signal) =>
    request("/cases/grouped-by-section", { params, signal }),
  updateCaseStatus: (caseId, data) =>
    request(`/cases/${encodeURIComponent(caseId)}/status`, { method: "PATCH", data }),
  alerts: (signal) => request("/alerts", { params: { limit: 200 }, signal }),
  evaluation: (signal) => request("/models/evaluation", { signal }),
  dataQuality: (signal) => request("/dashboard/data-quality", { signal }),
  predictFeeder: (data) => request("/predict/feeder", { method: "POST", data }),
  predictIrregularity: (data) => request("/predict/irregularity", { method: "POST", data }),
  predictAssessment: (data) => request("/predict/assessment", { method: "POST", data }),
  exportFeedersCsvUrl: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v && v !== "All")).toString();
    return `${apiBaseUrl}/export/feeders.csv${qs ? `?${qs}` : ""}`;
  },
  exportInspectionsCsvUrl: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v && v !== "All")).toString();
    return `${apiBaseUrl}/export/inspections.csv${qs ? `?${qs}` : ""}`;
  },
};
