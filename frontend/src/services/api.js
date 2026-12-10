
import axios from "axios";
import {
  createDemoReport,
  demoScenarios
} from "../mocks/mockData";

export const DEMO_MODE =
  import.meta.env.VITE_MOCK_MODE !== "false";

const api = axios.create({
  baseURL:
    import.meta.env.VITE_API_URL ||
    "http://localhost:8000",
  timeout: 120000
});

const storageKey = DEMO_MODE
  ? "supplyguard-demo-v1"
  : "supplyguard-live-v1";

export function loadReports() {
  try {
    return JSON.parse(
      localStorage.getItem(storageKey) || "[]"
    );
  } catch {
    return [];
  }
}

export function saveReports(reports) {
  localStorage.setItem(
    storageKey,
    JSON.stringify(reports)
  );
}

function normalize(data) {
  const report =
    data?.report ??
    data?.mitigation_report ??
    data?.MitigationReport ??
    data;

  if (!report || !(report.incident_id || data?.incident_id)) {
    throw new Error(
      "Backend did not return a valid incident report."
    );
  }

  return {
    ...report,
    incident_id: report.incident_id ?? data.incident_id,
    status: report.status ?? data.status
  };
}

const pause = () =>
  new Promise((resolve) => setTimeout(resolve, 500));

export async function analyzeIncident(
  formData,
  idempotencyKey
) {
  if (DEMO_MODE) {
    const existing = loadReports().find(
      (r) => r._demo_key === idempotencyKey
    );

    if (existing) return existing;

    await pause();

    const scenario = demoScenarios.find(
      (s) => s.id === formData.get("scenario_id")
    );

    if (!scenario) {
      throw new Error(
        "Demo mode supports only sample scenarios. Switch to live mode to analyze documents."
      );
    }

    return {
      ...createDemoReport(scenario),
      _demo_key: idempotencyKey
    };
  }

  const { data } = await api.post(
    "/api/v1/incidents/ingest",
    formData,
    {
      headers: {
        "Idempotency-Key": idempotencyKey
      }
    }
  );

  return normalize(data);
}

export async function getIncident(id) {
  if (DEMO_MODE) {
    const report = loadReports().find(
      (r) => r.incident_id === id
    );

    if (!report) {
      throw new Error("Incident not found.");
    }

    return report;
  }

  const { data } = await api.get(
    `/api/v1/incidents/${encodeURIComponent(id)}`
  );

  return normalize(data);
}

export async function approveIncident(id, key) {
  if (DEMO_MODE) {
    await pause();
    const report = await getIncident(id);

    return {
      ...report,
      status: "COMPLETED"
    };
  }

  const { data } = await api.post(
    `/api/v1/incidents/${encodeURIComponent(id)}/approve`,
    {},
    {
      headers: {
        "X-API-Key": key
      }
    }
  );

  const report = normalize(data);

  return report.financial_breakdown
    ? report
    : getIncident(id);
}

export async function checkHealth() {
  if (DEMO_MODE) {
    return { status: "demo" };
  }

  const { data } = await api.get("/health", {
    timeout: 5000
  });

  return data;
}

export function errorMessage(error) {
  const detail = error.response?.data?.detail;

  return typeof detail === "string"
    ? detail
    : detail
      ? JSON.stringify(detail)
      : error.message || "Request failed.";
}

export const money = (value) => {
  if (
    value == null ||
    value === "" ||
    !Number.isFinite(Number(value))
  ) {
    return "—";
  }

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2
  }).format(Number(value));
};

export const confidence = (value) =>
  value == null || !Number.isFinite(Number(value))
    ? "—"
    : `${(Number(value) * 100).toFixed(0)}%`;
