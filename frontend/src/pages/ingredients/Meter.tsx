/** Pore-clogging meter (legacy `meter`): five bars, coloured by level. */
export function Meter({ value }: { value: number | null }) {
  if (value == null) return <span className="xs subtle">Not rated</span>;
  const cls = value <= 1 ? "low" : value <= 2 ? "mid" : "";
  return (
    <span className="row" style={{ gap: 8 }}>
      <span className={`meter ${cls}`} role="img" aria-label={`${value} out of 5`}>
        {[1, 2, 3, 4, 5].map((n) => <i key={n} className={n <= value ? "on" : ""} />)}
      </span>
      <span className="xs subtle">{value}/5</span>
    </span>
  );
}
