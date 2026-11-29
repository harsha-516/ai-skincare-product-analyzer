import { useEffect } from "react";

/** Sets document.title. Pass the full title (e.g. "Products — SkinAnalyzer"). */
export function usePageTitle(title: string): void {
  useEffect(() => { document.title = title; }, [title]);
}

/** Sets document.title and the <meta name="description"> text (created if missing). */
export function usePageMeta(title: string, description: string): void {
  usePageTitle(title);
  useEffect(() => {
    let tag = document.head.querySelector<HTMLMetaElement>('meta[name="description"]');
    if (!tag) {
      tag = document.createElement("meta");
      tag.name = "description";
      document.head.appendChild(tag);
    }
    tag.content = description;
  }, [description]);
}
