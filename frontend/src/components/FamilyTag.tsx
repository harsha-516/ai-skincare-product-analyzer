import { FAMILY_SHORT, WARN_FAMILIES } from "../lib/labels";

export function FamilyTag({ family }: { family: string }) {
  return (
    <span className={`tag ${WARN_FAMILIES.has(family) ? "tag-amber" : "tag-line"}`}>
      {FAMILY_SHORT[family] ?? family}
    </span>
  );
}
