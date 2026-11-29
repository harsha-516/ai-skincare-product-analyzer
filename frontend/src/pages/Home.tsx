import { usePageTitle } from "../hooks/usePageTitle";

// Phase-1 stub: replaced by the page agents.
export default function Home() {
  usePageTitle("SkinAnalyzer — skincare matched to your skin, budget and ingredient needs");
  return (
    <main className="container" id="main">
      <h1>Read the back of the box before you buy.</h1>
    </main>
  );
}
