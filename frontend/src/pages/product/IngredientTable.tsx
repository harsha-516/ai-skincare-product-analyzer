import { Link } from "react-router-dom";
import type { ProductDetail } from "../../api/types";
import { FamilyTag } from "../../components/FamilyTag";
import { Icon } from "../../components/Icon";

/** The product's ingredients, each linking to its dictionary page, plus the no-full-list notice. */
export function IngredientTable({ p }: { p: ProductDetail }) {
  const keyNames = new Set(p.key_actives.map((a) => a.ingredient));
  return (
    <section style={{ paddingBottom: 48 }}>
      <div className="section-head" style={{ marginBottom: 20 }}>
        <div><h2>{p.has_full_list ? `${p.ingredient_count} ingredients, decoded` : "Ingredients"}</h2></div>
      </div>
      {!p.has_full_list ? (
        <div className="notice" style={{ marginBottom: 16 }}>
          <Icon name="info" />
          <span>
            {p.key_actives.length ? `Key actives: ${p.key_actives.map((a) => a.ingredient).join(", ")}. ` : ""}
            See the pack for the full ingredient list.
          </span>
        </div>
      ) : null}
      {p.ingredients.length ? (
        <div className="table-card"><div className="table-scroll">
          <table className="ing-table">
            <thead><tr><th>#</th><th>Ingredient</th><th>What it does</th><th>Flags</th></tr></thead>
            <tbody>
              {p.ingredients.map((i, ix) => (
                <tr key={`${i.key}-${ix}`}>
                  <td className="pos">{ix + 1}</td>
                  <td>
                    <Link to={`/ingredients/${encodeURIComponent(i.key)}`}><b>{i.name}</b></Link>
                    {keyNames.has(i.name) ? <>{" "}<span className="tag tag-clay">Key active</span></> : null}
                  </td>
                  <td className="small muted">{i.cureskin_function || i.function || "—"}</td>
                  <td>
                    <div className="tags">
                      {i.families.length ? i.families.map((f) => <FamilyTag key={f} family={f} />) : <span className="subtle small">—</span>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div></div>
      ) : null}
    </section>
  );
}
