
import { useState } from "react";

import {
  ShieldCheck,
  ArrowRight
} from "lucide-react";

import {
  approveIncident,
  DEMO_MODE,
  errorMessage,
  money,
  confidence
} from "../services/api";

export default function Approvals({
  reports,
  selectedId,
  onApproved,
  onOpen
}) {
  const pending = reports.filter(
    (r) => r.status === "PAUSED_HITL_REQUIRED"
  );

  const [chosen, setChosen] = useState(
    selectedId || ""
  );

  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const selected = pending.find(
    (r) => r.incident_id === chosen
  );

  async function submit(e) {
    e.preventDefault();

    if (busy || !selected) return;

    setBusy(true);
    setError("");

    try {
      const report = await approveIncident(
        selected.incident_id,
        key
      );

      setKey("");
      onApproved(report);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="page-intro">
        <span className="eyebrow">
          HUMAN-IN-THE-LOOP
        </span>

        <h1>Approval queue</h1>

        <p>
          Review high-exposure or low-confidence
          incidents before finalizing them.
        </p>
      </div>

      <section className="card panel">
        <h3>Pending incidents ({pending.length})</h3>

        {!pending.length ? (
          <div className="empty">
            <ShieldCheck size={32} />
            No pending approvals.
          </div>
        ) : (
          pending.map((r) => (
            <div
              className="queue-row"
              key={r.incident_id}
            >
              <div>
                <strong>
                  {r.demo_title ||
                    r.incident_id.slice(0, 8)}
                </strong>

                <small>
                  {money(
                    r.financial_breakdown?.total_exposure
                  )}
                  {" · Confidence "}
                  {confidence(r.confidence_score)}
                </small>
              </div>

              <button
                className="secondary"
                disabled={busy}
                onClick={() => onOpen(r.incident_id)}
              >
                Report
                <ArrowRight size={15} />
              </button>

              <button
                className="primary"
                disabled={busy}
                onClick={() => {
                  setChosen(r.incident_id);
                  setError("");
                  setKey("");
                }}
              >
                Select
              </button>
            </div>
          ))
        )}
      </section>

      {selected && (
        <form
          className="card panel form"
          onSubmit={submit}
        >
          <h3>
            Authorize incident{" "}
            {selected.incident_id.slice(0, 8)}
          </h3>

          <p className="muted">
            Approval resumes the saved workflow instead
            of repeating AI extraction.
          </p>

          {!DEMO_MODE ? (
            <label>
              Manager API key

              <input
                type="password"
                autoComplete="off"
                required
                disabled={busy}
                value={key}
                onChange={(e) => setKey(e.target.value)}
              />
            </label>
          ) : (
            <div className="notice">
              Demo approval only. No real supplier
              purchase or authorization will occur.
            </div>
          )}

          {error && (
            <div className="error" role="alert">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="primary"
            disabled={busy || (!DEMO_MODE && !key)}
          >
            <ShieldCheck size={18} />

            {busy ? "Approving..." : "Confirm approval"}
          </button>
        </form>
      )}
    </>
  );
}
