
export default function StatCard({
  label,
  value,
  icon: Icon,
  detail,
  tone = ""
}) {
  return (
    <article className="stat card">
      <div className="stat-top">
        <span>{label}</span>

        {Icon && (
          <span className={`stat-icon ${tone}`}>
            <Icon size={20} />
          </span>
        )}
      </div>

      <strong>{value}</strong>

      {detail && <small>{detail}</small>}
    </article>
  );
}
