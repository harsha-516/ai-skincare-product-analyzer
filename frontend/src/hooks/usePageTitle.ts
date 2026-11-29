import { useEffect } from "react";

/** Sets document.title. Pass the full title (e.g. "Products — SkinAnalyzer"). */
export function usePageTitle(title: string): void {
  useEffect(() => { document.title = title; }, [title]);
}
