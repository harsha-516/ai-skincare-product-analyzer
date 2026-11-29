import { Link } from "react-router-dom";
import { Icon } from "../components/Icon";
import { usePageTitle } from "../hooks/usePageTitle";

export default function NotFound() {
  usePageTitle("Page not found — SkinAnalyzer");
  return (
    <main className="container" id="main">
      <div className="card empty" style={{ marginTop: 40 }}>
        <div className="icon-badge"><Icon name="search" /></div>
        <h1 style={{ fontSize: "1.4rem" }}>Page not found</h1>
        <p className="muted small" style={{ marginTop: 6 }}>That page does not exist.</p>
        <p style={{ marginTop: 16 }}><Link className="btn btn-primary" to="/">Back to the home page</Link></p>
      </div>
    </main>
  );
}
