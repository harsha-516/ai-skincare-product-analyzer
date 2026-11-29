import { Icon } from "./Icon";

export function ErrorState({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : String(error ?? "");
  return (
    <div className="card empty" role="alert">
      <div className="icon-badge"><Icon name="alert" /></div>
      <h3>Something went wrong</h3>
      <p className="muted small" style={{ marginTop: 6 }}>{message}. Please refresh the page.</p>
    </div>
  );
}
