
import {
  ArrowLeft,
  AlertTriangle,
  FileText,
  Truck,
  IndianRupee,
  Gauge,
  RefreshCw
} from "lucide-react";

import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";

import {
  money,
  confidence
} from "../services/api";

export default function IncidentReport({
  report: r,
  onBack,
  onApprove,
  onRefresh
}) {
  if (!r) {
    return (
      <div className="empty">
        Select an incident to view its report.
      </div>
    );
  }

  const f = r.financial_breakdown || {};
  const plan = r.recommended_plan || {};
  const metrics = r.metrics || {};

  const paused =
    r.status === "PAUSED_HITL_REQUIRED";

  const alerts = r.conflict_alerts || [];
  const citations = r.citations || [];
  const vendors = plan.vendor_allocations || [];

  return (
    <>
      <div className="report-top">
        <button className="secondary" onClick={onBack}>
          <ArrowLeft size={17} />
          Back to history
        </button>

        <button
          className="secondary"
          onClick={() => onRefresh(r.incident_id)}
        >
          <RefreshCw size={16} />
          Refresh report
        </button>
      </div>

      <div className="page-intro">
        <span className="eyebrow">MITIGATION REPORT</span>

        <h1>{r.demo_title || "Incident analysis"}</h1>

        <div className="inline">
          <StatusBadge status={r.status} />
          <code>{r.incident_id}</code>
        </div>
      </div>

      {paused && (
        <div className="approval-banner">
          <AlertTriangle size={25} />

          <div>
            <strong>Human approval required</strong>

            <p>
              {Number(f.total_exposure) > 850000
                ? "Financial exposure exceeds ₹8,50,000. "
                : ""}

              {r.confidence_score != null &&
              Number(r.confidence_score) < 0.85
                ? "Confidence is below 85%. "
                : ""}

              Review the report before finalizing.
            </p>
          </div>

          <button
            className="primary"
            onClick={() => onApprove(r.incident_id)}
          >
            Review & approve
          </button>
        </div>
      )}

      <div className="stats">
        <StatCard
          label="Contractual penalty"
          value={money(f.base_penalty)}
          icon={IndianRupee}
        />

        <StatCard
          label="Extra backup cost"
          value={money(f.backup_cost)}
          icon={Truck}
        />

        <StatCard
          label="Total exposure"
          value={money(f.total_exposure)}
          icon={IndianRupee}
          tone="amber"
        />

        <StatCard
          label="AI confidence"
          value={confidence(r.confidence_score)}
          icon={Gauge}
        />
      </div>

      <section className="card panel">
        <h3>Affected purchase orders</h3>

        <div className="chips">
          {(r.affected_pos || []).map((id) => (
            <span key={id} className="chip">
              {id}
            </span>
          ))}

          {!r.affected_pos?.length && (
            <p className="muted">
              No affected orders reported.
            </p>
          )}
        </div>
      </section>

      <section className="card panel">
        <div className="section-title">
          <h3>Recommended supplier allocation</h3>

          {plan.all_shortages_covered != null && (
            <span
              className={`status ${
                plan.all_shortages_covered
                  ? "green"
                  : "amber"
              }`}
            >
              {plan.all_shortages_covered
                ? "All shortages covered"
                : "Uncovered shortage"}
            </span>
          )}
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>PO / SKU</th>
                <th>Vendor</th>
                <th>Quantity</th>
                <th>Unit price</th>
                <th>Arrival</th>
                <th>Extra cost</th>
              </tr>
            </thead>

            <tbody>
              {vendors.map((v, i) => (
                <tr key={i}>
                  <td>
                    {v.po_id || "—"}
                    <small>{v.sku}</small>
                  </td>

                  <td>{v.vendor_id || "—"}</td>

                  <td>{v.quantity ?? "—"}</td>

                  <td>{money(v.unit_price_inr)}</td>

                  <td>{v.arrival_date || "—"}</td>

                  <td>{money(v.additional_cost_inr)}</td>
                </tr>
              ))}

              {!vendors.length && (
                <tr>
                  <td colSpan="6">
                    No backup vendor allocation reported.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card panel">
        <h3>
          <FileText size={19} />
          Contract evidence
        </h3>

        {citations.length ? (
          citations.map((c, i) => (
            <article className="citation" key={i}>
              <strong>
                {c.doc_name || "Document"} · Section{" "}
                {c.section || "—"}{" "}
                {c.page != null ? `· Page ${c.page}` : ""}
              </strong>

              <blockquote>
                {c.quote || "No quoted text returned."}
              </blockquote>
            </article>
          ))
        ) : (
          <p className="muted">
            No source citations returned.
          </p>
        )}
      </section>

      <section className="card panel">
        <h3>Conflict alerts</h3>

        {alerts.length ? (
          alerts.map((a, i) => (
            <div className="notice" key={i}>
              <AlertTriangle size={18} />

              <div>
                {typeof a === "string" ? (
                  a
                ) : (
                  <>
                    <strong>
                      {a.message ||
                        a.description ||
                        a.type ||
                        "Conflicting source information"}
                    </strong>

                    <pre>
                      {JSON.stringify(a, null, 2)}
                    </pre>
                  </>
                )}
              </div>
            </div>
          ))
        ) : (
          <p className="muted">
            No conflict alerts reported.
          </p>
        )}
      </section>

      <section className="card panel">
        <h3>Execution metrics</h3>

        <div className="metric-grid">
          <div>
            <small>Latency</small>

            <strong>
              {metrics.latency_ms == null
                ? "Not measured"
                : `${metrics.latency_ms} ms`}
            </strong>
          </div>

          <div>
            <small>Tokens</small>

            <strong>
              {metrics.total_tokens ?? "Not measured"}
            </strong>
          </div>

          <div>
            <small>Estimated cost</small>

            <strong>
              {metrics.estimated_cost_usd == null
                ? "Not measured"
                : `$${metrics.estimated_cost_usd}`}
            </strong>
          </div>
        </div>
      </section>
    </>
  );
}
