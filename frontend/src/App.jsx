
import { useState } from "react";

import Sidebar from "./components/Sidebar";
import Header from "./components/Header";

import Dashboard from "./pages/Dashboard";
import NewIncident from "./pages/NewIncident";
import IncidentReport from "./pages/IncidentReport";
import Approvals from "./pages/Approvals";
import History from "./pages/History";

import {
  DEMO_MODE,
  loadReports,
  saveReports,
  getIncident,
  errorMessage
} from "./services/api";

import "./App.css";

const titles = {
  dashboard: "Overview",
  new: "New incident",
  report: "Mitigation report",
  approvals: "Approvals",
  history: "Incident history"
};

export default function App() {
  const [page, setPage] = useState("dashboard");
  const [reports, setReports] = useState(loadReports);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);

  function navigate(p) {
    setPage(p);
    setError("");
    setNotice("");

    if (p === "approvals") {
      setSelected(null);
    }
  }

  function store(report) {
    const next = [
      report,
      ...reports.filter(
        (r) => r.incident_id !== report.incident_id
      )
    ];

    setReports(next);

    try {
      saveReports(next);
    } catch {
      setNotice("Browser storage is unavailable.");
    }

    setSelected(report.incident_id);
    setPage("report");
  }

  function open(id) {
    setSelected(id);
    setPage("report");
    setError("");
    setNotice("");
  }

  async function refresh(id) {
    if (!id || loading) return;

    setLoading(true);
    setError("");

    try {
      const report = await getIncident(id);
      store(report);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  }

  const report = reports.find(
    (r) => r.incident_id === selected
  );

  const pending = reports.filter(
    (r) => r.status === "PAUSED_HITL_REQUIRED"
  ).length;

  return (
    <div className="shell">
      <Sidebar
        page={page}
        navigate={navigate}
        pending={pending}
      />

      <main className="workspace">
        <Header title={titles[page]} />

        <div className="main-content">

          {DEMO_MODE && (
            <div className="demo-banner">
              <strong>DEMO MODE</strong>
              Illustrative data only — no live AI
              or ERP requests.
            </div>
          )}

          {notice && (
            <div className="notice">{notice}</div>
          )}

          {error && (
            <div className="error">{error}</div>
          )}

          {loading && (
            <div className="notice">
              Retrieving incident...
            </div>
          )}

          {page === "dashboard" && (
            <Dashboard
              reports={reports}
              onNew={() => navigate("new")}
              onOpen={open}
            />
          )}

          {page === "new" && (
            <NewIncident onResult={store} />
          )}

          {page === "report" && (
            <IncidentReport
              report={report}
              onBack={() => navigate("history")}
              onApprove={(id) => {
                setSelected(id);
                setPage("approvals");
              }}
              onRefresh={refresh}
            />
          )}

          {page === "approvals" && (
            <Approvals
              key={selected || "queue"}
              reports={reports}
              selectedId={selected}
              onApproved={store}
              onOpen={open}
            />
          )}

          {page === "history" && (
            <History
              reports={reports}
              onOpen={open}
              onLookup={refresh}
            />
          )}

        </div>

        <footer>
          SupplyGuard · AI-assisted Supply Chain Mitigation
          · HCLTech Hackathon Prototype
        </footer>
      </main>
    </div>
  );
}
