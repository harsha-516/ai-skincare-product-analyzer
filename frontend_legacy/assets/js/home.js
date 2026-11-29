import { api, mountChrome, revealOnScroll, icon, esc, num, money, productCard, productVisual, skeletonCards,
  CONCERN_ICON, CONCERN_SHORT, FAMILY_SHORT, $, $$ } from "./ui.js";

mountChrome();

const TILE_TINTS = ["#f6e9e2", "#e9eee5", "#efe6ee", "#e5ebf1", "#f5ecd9"];

// The same sample profile shown in the hero card, answered live by the API.
const SAMPLE = {
  skin_type: "oily", sensitivity: "high", concerns: ["acne", "dark_spots"], category: "Serum",
  budget_min: 0, budget_max: 800, avoid_families: ["fragrance", "essential_oils", "drying_alcohol"], limit: 1,
};

async function hero() {
  try {
    const r = await api.recommend(SAMPLE);
    const top = r.results[0];
    if (!top) { $("#pv-match").remove(); return; }
    const p = top.product;
    $("#pv-match").innerHTML = `
      <div class="pv-head"><span class="rank-label">Best match for this example</span><span class="tag">Live result</span></div>
      <a class="pv-main" href="product.html?id=${encodeURIComponent(p.id)}">
        ${productVisual(p, { width: 200 })}
        <div><div class="pv-brand">${esc(p.brand)}</div>
          <div class="pv-name">${esc(p.name)}</div>
          <div class="pv-price"><b>${money(p.price)}</b> on ${esc(p.brand)}'s store</div></div>
        <div class="ring" style="--v:${Math.round(top.score * 100)}"><div><b>${Math.round(top.score * 100)}</b><small>match</small></div></div>
      </a>
      <div class="pv-reason">
        <ul class="check-list">${[top.reasons.find((t) => t.startsWith("For ")) ?? top.reasons[0]].filter(Boolean).map((t) => `<li>${icon("check")}<span>${esc(t)}</span></li>`).join("")}</ul>
        <p class="xs subtle" style="margin-top:8px">${num(r.total - r.eligible)} of ${num(r.total)} products filtered out by these rules</p>
      </div>`;
    if (top.warnings.length) {
      $("#pv-warn").innerHTML = `<h3 class="is-warn">Worth knowing</h3><ul class="check-list">${top.warnings.map((t) => `<li>${icon("alert")}<span>${esc(t)}</span></li>`).join("")}</ul>`;
      $("#pv-warn").classList.remove("hidden");
    }
    carton(p.id);
  } catch {
    $("#pv-match").remove();
  }
}

// The best match's published ingredient list, printed like the back of its box.
// Flagged ingredients are highlighted; pregnancy cautions and strong actives are underlined in red.
const RED_FLAGS = new Set(["pregnancy_caution", "strong_actives"]);
async function carton(id) {
  try {
    const d = await api.product(id);
    if (!d.ingredients?.length) return;
    let n = 0;
    let reds = 0;
    const list = d.ingredients.map((i) => {
      if (!i.families.length) return esc(i.name);
      const red = i.families.some((f) => RED_FLAGS.has(f));
      if (red) reds++;
      const flags = i.families.map((f) => FAMILY_SHORT[f] || f).join(", ");
      return `<mark class="${red ? "warn" : ""}" style="--i:${n++}">${esc(i.name)}<span class="sr-only"> (flagged: ${esc(flags)})</span></mark>`;
    }).join(", ");
    $("#pv-inci").innerHTML = `<b>Ingredients:</b> ${list}.`;
    $("#pv-inci").classList.remove("hidden");
    if (n) $("#pv-legend").classList.remove("hidden");
    $("#pv-legend .lg-mark").classList.toggle("hidden", n === reds);
    $("#pv-legend .lg-warn").classList.toggle("hidden", !reds);
  } catch {
    // The rest of the example still stands without the list.
  }
}

async function concernsAndStats() {
  const m = await api.meta();
  $$('[data-meta="products"]').forEach((el) => (el.textContent = num(m.products)));
  $$('[data-meta="ingredients"]').forEach((el) => (el.textContent = num(m.ingredients)));
  $$('[data-meta="brands"]').forEach((el) => (el.textContent = num(m.brands)));
  $$('[data-meta="median"]').forEach((el) => (el.textContent = money(m.price_median ?? 449)));
  $("#brands").innerHTML = Object.entries(m.brand_counts).sort((a, b) => b[1] - a[1]).map(([b, n]) => `
    <a class="brand-tile reveal" href="products.html?brand=${encodeURIComponent(b)}"><span><strong>${esc(b)}</strong>
      <span class="xs subtle" style="display:block">${num(n)} products</span><span class="xs subtle" style="display:block">${esc(m.stores[b]?.domain || "")}</span></span>${icon("arrow")}</a>`).join("");
  $("#concerns").innerHTML = Object.entries(m.concerns).map(([k, label], i) => `
    <a class="tile reveal" href="products.html?concern=${encodeURIComponent(k)}" style="--tile:${TILE_TINTS[i % TILE_TINTS.length]}">
      <div class="icon-badge">${icon(CONCERN_ICON[k])}</div>
      <div><h3>${esc(CONCERN_SHORT[k] || label)}</h3><p class="small muted" style="margin-top:4px">${num(m.concern_counts[k])} products with a targeted active</p></div>
    </a>`).join("");
  revealOnScroll();
}

const FAV_CATS = ["Serum", "Sunscreen", "Moisturiser", "Cleanser"];
let favSeq = 0;
async function favourites(cat) {
  const mine = ++favSeq; // a slow response for an earlier tab must not overwrite the current one
  $$("#fav-tabs .chip").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.c === cat)));
  $("#favourites").innerHTML = skeletonCards(4);
  const r = await api.products({ category: cat, sort: "featured", page_size: 4 });
  if (mine !== favSeq) return;
  $("#favourites").innerHTML = r.items.map((p) => productCard(p)).join("");
}
$("#fav-tabs").innerHTML = FAV_CATS.map((c) => `<button type="button" class="chip" data-c="${c}">${c}</button>`).join("");
$("#fav-tabs").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) favourites(b.dataset.c); });

revealOnScroll();
hero();
concernsAndStats();
favourites("Serum");
