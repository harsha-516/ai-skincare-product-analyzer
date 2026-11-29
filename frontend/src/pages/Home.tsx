import { Link } from "react-router-dom";
import { Icon } from "../components/Icon";
import { useMeta } from "../hooks/useMeta";
import { usePageMeta } from "../hooks/usePageTitle";
import { useRevealOnScroll } from "../hooks/useRevealOnScroll";
import { money, num } from "../lib/format";
import { CONCERN_ICON, CONCERN_SHORT, TILE_TINTS } from "../lib/labels";
import { Favourites } from "./home/Favourites";
import { Preview } from "./home/Preview";

const FAQ: readonly (readonly [string, string])[] = [
  ["Is this a medical diagnosis?", "No. SkinAnalyzer gives informational guidance based on ingredient lists and your answers. If your skin is painful, infected, bleeding or not improving, please see a dermatologist."],
  ["What happens to my selfie?", "Our AI skin scan runs entirely in your browser. It reads your photo, spots visible breakouts and suggests updates to your answers, which you can accept or ignore. The photo is never uploaded or stored."],
  ["How is the match score calculated?", "Products that break any of your rules are removed first. The rest get a weighted score: 35% concern match (which ingredients target your concerns), 25% preferred ingredients, 20% skin-type fit and 20% budget fit. Parts you leave blank are skipped and the rest are rebalanced."],
  ["Where do the prices come from?", "From each brand's official Indian online store, on the date shown on the product page. Prices and offers change, so the \"Buy\" button always opens the brand's live page."],
  ["Can I compare prices on other stores?", "Yes. Every product has \"Compare on\" buttons for Amazon, Flipkart, Nykaa, Myntra, Meesho and Purplle, so you can check in one tap."],
  ["Do brands pay to be recommended?", "No. There are no sponsored placements and no affiliate links. The ranking only uses your answers and the product's ingredients, price and labels."],
];

const FEATURES: readonly (readonly [string, string, string])[] = [
  ["shield", "Your rules are never broken", "Your budget, product type and ingredient rules are applied before anything is ranked, so a product that breaks one is never shown."],
  ["flask", "Ingredient-level checks", "Published ingredient lists are matched to the EU CosIng database, then flagged for fragrance allergens, pore-clogging ratings and pregnancy cautions."],
  ["lock", "Private by design", "Your selfie is analysed by AI on your own device and is never uploaded. We do not need an account, an email or a phone number."],
  ["eye", "Every pick explained", "See which ingredient answers each concern, how the score was built, and anything worth a second look before you buy."],
];

const STEPS: readonly (readonly [string, string])[] = [
  ["Tell us about your skin", "Skin type, sensitivity, up to four concerns, your budget, and any ingredient you are allergic to or simply prefer to avoid."],
  ["We filter before we rank", "Out of budget, wrong category, or contains something you avoid? It is removed before scoring, and no rating can bring it back."],
  ["Get ranked picks, with reasons", "What remains is scored on your concerns, preferred ingredients, skin type and budget, and each pick says why it is there."],
];

export default function Home() {
  usePageMeta("SkinAnalyzer — skincare matched to your skin, budget and ingredient needs",
    "Tell us about your skin and what you avoid. SkinAnalyzer checks every ingredient, filters out what breaks your rules and explains every recommendation.");
  const { data: m } = useMeta();
  useRevealOnScroll([!!m]);
  const brands = m ? Object.entries(m.brand_counts).sort((a, b) => b[1] - a[1]) : [];
  const concerns = m ? Object.entries(m.concerns) : [];

  return (
    <main id="main">
      <section className="hero">
        <div className="container">
          <div>
            <p className="pill-note">Real products and <b>₹ prices</b> from India's skincare brands</p>
            <h1>Read the back of the box before you buy.</h1>
            <p className="lead">Tell us your skin type, what bothers you, your budget and what you react to. We check products from
              Minimalist, The Derma Co, Dr. Sheth's, Dot &amp; Key and more, remove anything that breaks your rules, and explain
              why each one made your shortlist, with a direct link to buy it.</p>
            <div className="hero-actions">
              <Link className="btn btn-primary" to="/analyze">Start your free analysis</Link>
              <Link className="btn" to="/products">Browse products</Link>
            </div>
            <div className="trust">
              <div><strong data-meta="products">{m ? num(m.products) : "–"}</strong><span>products analysed</span></div>
              <div><strong data-meta="brands">{m ? num(m.brands) : "–"}</strong><span>Indian brands</span></div>
              <div><strong data-meta="median">{m?.price_median != null ? money(m.price_median) : "–"}</strong><span>typical price</span></div>
            </div>
          </div>
          <Preview />
        </div>
      </section>

      <section className="home-section" id="how">
        <div className="container">
          <div className="section-head">
            <h2>Three steps to a shortlist<br />you actually understand</h2>
            <p className="muted">No quizzes that end in a sales pitch. Your answers become rules, and the rules come first.</p>
          </div>
          <ol className="steps-row">
            {STEPS.map(([title, body], i) => (
              <li className="step" key={title}><span className="num" aria-hidden="true">{i + 1}</span>
                <h3>{title}</h3><p className="muted small">{body}</p></li>
            ))}
          </ol>
        </div>
      </section>

      <section className="home-section">
        <div className="container">
          <div className="section-head">
            <h2>Start with what bothers you</h2>
            <Link className="link" to="/products">View all products</Link>
          </div>
          <div className="index-grid" id="concerns">
            {concerns.map(([k, label], i) => (
              <Link key={k} className="tile reveal" to={`/products?concern=${encodeURIComponent(k)}`}
                style={{ "--tile": TILE_TINTS[i % TILE_TINTS.length] } as React.CSSProperties}>
                <div className="icon-badge"><Icon name={CONCERN_ICON[k] ?? "dot"} /></div>
                <div><h3>{CONCERN_SHORT[k] ?? label}</h3>
                  <p className="small muted" style={{ marginTop: 4 }}>{num(m?.concern_counts[k] ?? 0)} products with a targeted active</p></div>
              </Link>
            ))}
          </div>
        </div>
      </section>

      <section className="home-section">
        <div className="container">
          <div className="section-head">
            <h2>India's skincare brands, side by side</h2>
            <p className="muted">Every product links to the exact page on the brand's own store.</p>
          </div>
          <div className="index-grid" id="brands">
            {brands.map(([b, n]) => {
              const domain = m?.stores[b]?.domain;
              return (
                <Link key={b} className="brand-tile reveal" to={`/products?brand=${encodeURIComponent(b)}`}>
                  <span><strong>{b}</strong>
                    <span className="xs subtle" style={{ display: "block" }}>{num(n)} products</span>
                    <span className="xs subtle" style={{ display: "block" }}>{typeof domain === "string" ? domain : ""}</span></span>
                  <Icon name="arrow" />
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      <section className="home-section">
        <div className="container">
          <Favourites />
        </div>
      </section>

      <section className="home-section">
        <div className="container">
          <div className="band">
            <div className="section-head">
              <h2>Built to be trusted,<br />not to sell you more</h2>
              <p className="muted">Every rule you set is enforced, every flag comes from published ingredient data, and your photo never leaves your device.</p>
            </div>
            <div className="grid grid-2">
              {FEATURES.map(([icon, title, body]) => (
                <div className="feature" key={title}><div className="icon-badge"><Icon name={icon} /></div>
                  <div><h3>{title}</h3><p className="muted small" style={{ marginTop: 6 }}>{body}</p></div></div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="home-section" id="data">
        <div className="container">
          <div className="section-head">
            <h2>Real products. Published references.</h2>
            <p className="muted">Product details come straight from brands, and ingredient insights from trusted references.</p>
          </div>
          <div className="sources">
            <div><h3>Brands' official stores</h3>
              <p className="muted small"><b data-meta="products">{m ? num(m.products) : "500+"}</b> face-care products, with ₹ prices, sizes and photos read from each brand's official Indian online store, and a direct link to every product.</p></div>
            <div><h3>EU CosIng database</h3>
              <p className="muted small">The European Commission's official cosmetic ingredient inventory: INCI names, functions and legal restrictions.</p></div>
            <div><h3>Dermatologist-reviewed flags</h3>
              <p className="muted small">CureSkin's Indian Skincare Ingredient Flags (CC BY 4.0): pore-clogging ratings, fungal-acne triggers, fragrance allergens and pregnancy cautions.</p></div>
          </div>
        </div>
      </section>

      <section className="home-section" id="faq">
        <div className="container faq-wrap">
          <div><h2>Questions, answered</h2>
            <p className="muted" style={{ marginTop: 14 }}>Still unsure? Try the analysis. It takes about two minutes and needs no account.</p></div>
          <div className="faq">
            {FAQ.map(([q, a]) => (
              <details key={q}><summary>{q} <Icon name="plus" /></summary><p>{a}</p></details>
            ))}
          </div>
        </div>
      </section>

      <section className="home-section">
        <div className="container">
          <div className="cta-band">
            <div><h2>Ready to meet your shortlist?</h2>
              <p>Two minutes, no account, and every recommendation comes with its reasons.</p></div>
            <Link className="btn btn-primary" to="/analyze">Start your free analysis</Link>
          </div>
        </div>
      </section>
    </main>
  );
}
