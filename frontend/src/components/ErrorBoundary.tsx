import { Component, type ErrorInfo, type ReactNode } from "react";
import { ErrorState } from "./ErrorState";

interface Props { children: ReactNode; resetKey?: string }
interface State { error: unknown }

/** Catches render errors in the routed page so the header and footer stay up. Resets when `resetKey` changes. */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: unknown): State {
    return { error: error ?? new Error("Unknown error") };
  }

  componentDidCatch(error: unknown, info: ErrorInfo): void {
    console.error("Page error", error, info.componentStack);
  }

  componentDidUpdate(prev: Props): void {
    if (this.state.error && prev.resetKey !== this.props.resetKey) this.setState({ error: null });
  }

  render(): ReactNode {
    if (this.state.error === null) return this.props.children;
    return (
      <main id="main" className="container" style={{ paddingTop: 48 }}>
        <h1 className="sr-only">Error</h1>
        <ErrorState heading="h2" error={this.state.error} onReload={() => window.location.reload()} />
      </main>
    );
  }
}
