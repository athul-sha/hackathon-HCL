
const statuses = {
  COMPLETED: ["Completed", "green"],
  PAUSED_HITL_REQUIRED: ["Approval required", "amber"],
  FAILED: ["Failed", "red"]
};

export default function StatusBadge({ status }) {
  const [label, tone] =
    statuses[status] || [status || "Unknown", "neutral"];

  return (
    <span className={`status ${tone}`}>
      <span />
      {label}
    </span>
  );
}
