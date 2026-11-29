import { Link } from "react-router-dom";
import { Icon } from "../components/Icon";
import { usePageMeta } from "../hooks/usePageTitle";

export default function NotFound() {
  usePageMeta("Page not found — SkinAnalyzer", "The page you are looking for does not exist.");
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
