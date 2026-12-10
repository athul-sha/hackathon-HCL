
import { useState } from "react";
import { Search, ArrowRight } from "lucide-react";

import StatusBadge from "../components/StatusBadge";
import { money, confidence } from "../services/api";

export default function History({
  reports,
  onOpen,
  onLookup
}) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [lookup, setLookup] = useState("");

  const list = reports.filter(
    (r) =>
      (status === "all" || r.status === status) &&
      [
        r.incident_id,
        r.demo_title,
        ...(r.affected_pos || [])
      ]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase())
  );

  return (
    <>
      <div className="page-intro">
        <span className="eyebrow">
          AUDIT & TRACEABILITY
        </span>

        <h1>Incident history</h1>

        <p>
          Reports analyzed or retrieved in this browser.
        </p>
      </div>

      <section className="card panel">
        <div className="filters">
          <label className="search">
            <Search size={18} />

            <input
              value={query}
              aria-label="Search incidents"
              placeholder="Search incident ID or PO"
              onChange={(e) =>
                setQuery(e.target.value)
              }
            />
          </label>

          <select
            value={status}
            aria-label="Filter status"
            onChange={(e) =>
              setStatus(e.target.value)
            }
          >
            <option value="all">All statuses</option>

            <option value="COMPLETED">
              Completed
            </option>

            <option value="PAUSED_HITL_REQUIRED">
              Approval required
            </option>

            <option value="FAILED">Failed</option>
          </select>
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Incident</th>
                <th>Status</th>
                <th>Exposure</th>
                <th>Confidence</th>
                <th>Report</th>
              </tr>
            </thead>

            <tbody>
              {list.map((r) => (
                <tr key={r.incident_id}>
                  <td>
                    {r.demo_title ||
                      r.incident_id.slice(0, 8)}

                    <small>
                      {r.affected_pos?.join(", ")}
                    </small>
                  </td>

                  <td>
                    <StatusBadge status={r.status} />
                  </td>

                  <td>
                    {money(
                      r.financial_breakdown?.total_exposure
                    )}
                  </td>

                  <td>
                    {confidence(r.confidence_score)}
                  </td>

                  <td>
                    <button
                      className="secondary"
                      onClick={() =>
                        onOpen(r.incident_id)
                      }
                    >
                      View
                      <ArrowRight size={15} />
                    </button>
                  </td>
                </tr>
              ))}

              {!list.length && (
                <tr>
                  <td colSpan="5">
                    No matching incidents.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <form
        className="card panel form"
        onSubmit={(e) => {
          e.preventDefault();
          onLookup(lookup.trim());
        }}
      >
        <h3>Retrieve by incident ID</h3>

        <label>
          Incident UUID

          <input
            required
            value={lookup}
            placeholder="Enter complete incident ID"
            onChange={(e) =>
              setLookup(e.target.value)
            }
          />
        </label>

        <button
          className="secondary"
          disabled={!lookup.trim()}
        >
          Retrieve report
        </button>
      </form>
    </>
  );
}
