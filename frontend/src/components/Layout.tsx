import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { ErrorBoundary } from "./ErrorBoundary";
import { Icon } from "./Icon";

const NAV: readonly (readonly [string, string])[] = [
  ["/analyze", "Skin analysis"], ["/products", "Products"], ["/ingredients", "Ingredients"],
];

function Logo() {
  return (
    <Link className="logo" to="/">
      <svg className="logo-mark" viewBox="0 0 32 32" aria-hidden="true">
        <rect className="lm-box" width="32" height="32" rx="5" fill="#0f3b3d" />
        <path d="M16 7c4 4.6 6.5 8.2 6.5 11.4a6.5 6.5 0 0 1-13 0C9.5 15.2 12 11.6 16 7Z" fill="#e0a100" />
        <path className="lm-shine" d="M13.2 18.6a2.9 2.9 0 0 0 2.8 2.9" stroke="#0f3b3d" strokeWidth="1.6" fill="none" strokeLinecap="round" />
      </svg>
      SkinAnalyzer
    </Link>
  );
}

function Header() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  return (
    <header className={`site-header${scrolled ? " scrolled" : ""}`}>
      <div className="container">
        <Logo />
        <nav className={`nav${open ? " open" : ""}`} id="site-nav">
          {/* NavLink sets aria-current="page" and also matches /products/:id and /ingredients/:key,
              like the old site did for product.html and ingredient.html. */}
          {NAV.map(([to, label]) => <NavLink key={to} to={to}>{label}</NavLink>)}
        </nav>
        <div className="header-actions">
          <Link className="btn btn-primary btn-sm" to="/analyze">Start your analysis</Link>
          <button type="button" className="btn btn-ghost btn-icon menu-toggle" aria-label="Menu"
            aria-expanded={open} aria-controls="site-nav" onClick={() => setOpen((o) => !o)}>
            <Icon name="menu" />
          </button>
        </div>
      </div>
    </header>
  );
}

function Footer() {
  return (
    <footer className="site-footer">
      <div className="container">
        <div className="footer-grid">
          <div className="stack" style={{ "--gap": "16px" } as React.CSSProperties}>
            <Logo />
            <p className="small" style={{ maxWidth: 340 }}>Ingredient-aware skincare recommendations that respect your skin, your budget and the ingredients you avoid.</p>
          </div>
          <div><h2>Explore</h2><ul>
            <li><Link to="/analyze">Skin analysis</Link></li><li><Link to="/products">Products</Link></li><li><Link to="/ingredients">Ingredient dictionary</Link></li></ul></div>
          <div><h2>Shop by concern</h2><ul>
            <li><Link to="/products?concern=acne">Breakouts</Link></li><li><Link to="/products?concern=dark_spots">Dark spots</Link></li>
            <li><Link to="/products?concern=dryness">Dryness</Link></li><li><Link to="/products?concern=sun">Sun protection</Link></li></ul></div>
          <div><h2>Information</h2><ul>
            <li><Link to="/#how">How it works</Link></li><li><Link to="/#faq">FAQ</Link></li>
            <li><Link to="/#data">Data sources</Link></li><li><a href="/api/docs">Developer API</a></li></ul></div>
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} SkinAnalyzer. Guidance only, not a medical diagnosis.</span>
          <span>Prices and products from brands&apos; official Indian stores. Ingredient data: EU CosIng, CureSkin (CC BY 4.0).</span>
        </div>
      </div>
    </footer>
  );
}

/** decodeURIComponent that never throws (malformed %-sequences fall back to the raw text). */
export function safeDecode(value: string): string {
  try { return decodeURIComponent(value); } catch { return value; }
}

/** Scroll to the #hash target after navigation, or to the top for a new page. */
function ScrollManager() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (hash) {
      const el = document.getElementById(safeDecode(hash.slice(1)));
      if (el) { el.scrollIntoView(); return; }
    }
    window.scrollTo(0, 0);
  }, [pathname, hash]);
  return null;
}

/** Header, the routed page (each page renders its own <main>), and footer. */
export function Layout() {
  const { pathname } = useLocation();
  return (
    <>
      <ScrollManager />
      <Header />
      <ErrorBoundary resetKey={pathname}><Outlet /></ErrorBoundary>
      <Footer />
    </>
  );
}
