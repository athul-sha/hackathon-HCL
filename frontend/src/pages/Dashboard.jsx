
import {
  Activity,
  Clock3,
  CheckCircle2,
  IndianRupee,
  ArrowRight,
  Plus,
  ShieldAlert
} from "lucide-react";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid
} from "recharts";

import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { money } from "../services/api";

export default function Dashboard({
  reports,
  onNew,
  onOpen
}) {
  const pending = reports.filter(
    (r) => r.status === "PAUSED_HITL_REQUIRED"
  ).length;

  const complete = reports.filter(
    (r) => r.status === "COMPLETED"
  ).length;

  const total = reports.reduce(
    (sum, r) =>
      sum + Number(r.financial_breakdown?.total_exposure || 0),
    0
  );

  const chart = reports
    .slice(0, 6)
    .reverse()
    .map((r) => ({
      name:
        r.demo_title?.split(" ").slice(0, 2).join(" ") ||
        r.incident_id.slice(0, 7),

      Penalty: Number(
        r.financial_breakdown?.base_penalty || 0
      ),

      Backup: Number(
        r.financial_breakdown?.backup_cost || 0
      )
    }));

  return (
    <>
      <section className="hero">
        <div>
          <span className="eyebrow">
            SUPPLY CHAIN COMMAND CENTER
          </span>

          <h1>Stay ahead of disruption.</h1>

          <p>
            Analyze supplier delays, understand financial
            exposure and make evidence-backed mitigation
            decisions.
          </p>

          <button className="primary" onClick={onNew}>
            <Plus size={18} />
            Analyze new incident
          </button>
        </div>

        <div className="hero-icon">
          <ShieldAlert size={100} strokeWidth={1} />
        </div>
      </section>

      <div className="stats">
        <StatCard
          label="Total incidents"
          value={reports.length}
          icon={Activity}
          detail="This browser workspace"
        />

        <StatCard
          label="Pending approvals"
          value={pending}
          icon={Clock3}
          tone="amber"
          detail="Requires human review"
        />

        <StatCard
          label="Completed"
          value={complete}
          icon={CheckCircle2}
          tone="green"
          detail="Analysis finalized"
        />

        <StatCard
          label="Total exposure"
          value={money(total)}
          icon={IndianRupee}
          detail="Gross financial exposure"
        />
      </div>

      <div className="dashboard-grid">
        <section className="card panel">
          <h3>Financial exposure</h3>

          <p className="muted">
            Penalty and additional procurement cost by incident
          </p>

          {chart.length ? (
            <>
              <div className="legend">
                <span>
                  <i className="legend-penalty" />
                  Penalty
                </span>

                <span>
                  <i className="legend-backup" />
                  Backup cost
                </span>
              </div>

              <div className="chart">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chart}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      vertical={false}
                    />

                    <XAxis dataKey="name" fontSize={10} />

                    <YAxis
                      fontSize={11}
                      tickFormatter={(v) =>
                        v >= 100000
                          ? `${v / 100000}L`
                          : v >= 1000
                            ? `${v / 1000}k`
                            : v
                      }
                    />

                    <Tooltip formatter={(v) => money(v)} />

                    <Bar
                      dataKey="Penalty"
                      fill="#0f766e"
                      radius={[4, 4, 0, 0]}
                    />

                    <Bar
                      dataKey="Backup"
                      fill="#93c5fd"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </>
          ) : (
            <div className="empty">
              Analyze an incident to see financial data.
            </div>
          )}
        </section>

        <section className="card panel">
          <h3>Recent incidents</h3>

          <p className="muted">
            Latest reports from your workspace
          </p>

          {!reports.length ? (
            <div className="empty">No incidents yet.</div>
          ) : (
            reports.slice(0, 5).map((r) => (
              <button
                className="recent"
                key={r.incident_id}
                onClick={() => onOpen(r.incident_id)}
              >
                <div>
                  <strong>
                    {r.demo_title || r.incident_id.slice(0, 8)}
                  </strong>

                  <small>
                    {money(r.financial_breakdown?.total_exposure)}
                  </small>

                  <StatusBadge status={r.status} />
                </div>

                <ArrowRight size={17} />
              </button>
            ))
          )}
        </section>
      </div>
    </>
  );
}
