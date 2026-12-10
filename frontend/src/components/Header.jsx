
import { useEffect, useState } from "react";
import { Activity, ShieldCheck } from "lucide-react";
import { checkHealth, DEMO_MODE } from "../services/api";

export default function Header({ title }) {
  const [health, setHealth] = useState("Checking...");

  useEffect(() => {
    let active = true;

    checkHealth()
      .then((data) => {
        if (!active) return;

        if (DEMO_MODE) {
          setHealth("Demo mode");
        } else {
          const healthy = ["ok", "healthy", "ready", "up"]
            .includes(String(data.status).toLowerCase());

          setHealth(
            healthy ? "Backend online" : "Check backend health"
          );
        }
      })
      .catch(() => {
        if (active) setHealth("Backend unavailable");
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <header className="topbar">
      <div>
        <small>OPERATIONS / SUPPLY CHAIN</small>
        <h2>{title}</h2>
      </div>

      <div className="top-actions">
        <span className="health">
          <Activity size={15} />
          {health}
        </span>

        <span className="avatar">
          <ShieldCheck size={19} />
        </span>
      </div>
    </header>
  );
}
