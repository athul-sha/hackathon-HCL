
import {
  ShieldCheck,
  LayoutDashboard,
  FilePlus2,
  ClipboardCheck,
  History
} from "lucide-react";

const links = [
  ["dashboard", "Overview", LayoutDashboard],
  ["new", "New incident", FilePlus2],
  ["approvals", "Approvals", ClipboardCheck],
  ["history", "Incident history", History]
];

export default function Sidebar({ page, navigate, pending }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark">
          <ShieldCheck size={25} />
        </span>

        <div>
          SupplyGuard
          <small>DISRUPTION INTELLIGENCE</small>
        </div>
      </div>

      <div className="nav-label">WORKSPACE</div>

      <nav>
        {links.map(([id, title, Icon]) => (
          <button
            key={id}
            className={`nav-item ${page === id ? "active" : ""}`}
            onClick={() => navigate(id)}
          >
            <Icon size={19} />
            <span>{title}</span>

            {id === "approvals" && pending > 0 && (
              <b>{pending}</b>
            )}
          </button>
        ))}
      </nav>

      <div className="sidebar-footer">
        <ShieldCheck size={20} />
        <div>
          Human-controlled AI
          <small>Risk-aware decisions</small>
        </div>
      </div>
    </aside>
  );
}
