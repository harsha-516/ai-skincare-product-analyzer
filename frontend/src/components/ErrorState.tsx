import { Icon } from "./Icon";

interface Props {
  error: unknown;
  /** When given, a "Reload page" button is shown. */
  onReload?: () => void;
  /** Heading level for the title (default h3). */
  heading?: "h2" | "h3";
}

export function ErrorState({ error, onReload, heading: Heading = "h3" }: Props) {
  const message = error instanceof Error ? error.message : String(error ?? "");
  return (
    <div className="card empty" role="alert">
      <div className="icon-badge"><Icon name="alert" /></div>
      <Heading>Something went wrong</Heading>
      <p className="muted small" style={{ marginTop: 6 }}>{message}. Please refresh the page.</p>
      {onReload && (
        <p style={{ marginTop: 16 }}>
          <button type="button" className="btn btn-primary" onClick={onReload}>Reload page</button>
        </p>
      )}
    </div>
  );
}
