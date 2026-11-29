import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

/** /api/meta, fetched once per session (cached forever, retried on failure). */
export function useMeta() {
  return useQuery({ queryKey: ["meta"], queryFn: api.meta, staleTime: Infinity, gcTime: Infinity, retry: 2 });
}
