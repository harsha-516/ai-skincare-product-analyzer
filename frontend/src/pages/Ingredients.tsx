import { Icon } from "../components/Icon";
import { useMeta } from "../hooks/useMeta";
import { usePageMeta } from "../hooks/usePageTitle";
import { num } from "../lib/format";
import { GuideCards } from "./ingredients/GuideCards";
import { LookupTable } from "./ingredients/LookupTable";

export default function Ingredients() {
  usePageMeta("Ingredient dictionary — SkinAnalyzer",
    "What every skincare ingredient does, who it suits and what to watch for, with EU CosIng functions and dermatologist-reviewed flags.");
  const meta = useMeta();
  return (
    <main className="container" id="main">
      <section className="page-hero">
        <h1>Know what's in the bottle</h1>
        <p className="lead">
          Plain-English guides to the actives that matter, and a searchable reference for every one of the{" "}
          <b>{meta.data ? num(meta.data.ingredients) : "–"}</b> ingredients in our catalogue.
        </p>
      </section>
      <GuideCards />
      <LookupTable />
      <div className="notice" style={{ marginTop: 24 }}>
        <Icon name="info" />
        <span>General information about how ingredients are commonly used. Not medical advice, and no guarantee that a product will suit you. Patch-test anything new.</span>
      </div>
    </main>
  );
}
