import { useMutation, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { sendJson } from "@/api/client";

/** Dates are inclusive. */
export type ActivityFilters = { from?: string; to?: string; accounts: string[] };

export const NO_FILTERS: ActivityFilters = { accounts: [] };

export function isFiltered({ from, to, accounts }: ActivityFilters): boolean {
  return Boolean(from || to || accounts.length > 0);
}

/** `extra` entries that are blank are left out. */
export function filterParams(
  { from, to, accounts }: ActivityFilters,
  extra: Record<string, string | undefined> = {},
): URLSearchParams {
  const params = new URLSearchParams();
  const entries = { from, to, accounts: accounts.join(","), ...extra };
  for (const [key, value] of Object.entries(entries)) {
    if (value) {
      params.set(key, value);
    }
  }
  return params;
}

/** Any activity can change holdings, and income and transfers can change a sale's P&L. */
export function useRefreshActivities() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all(
      ["trades", "income", "transfers", "holdings"].map((key) =>
        queryClient.invalidateQueries({ queryKey: [key] }),
      ),
    );
}

/** `onSaved` runs even if the caller unmounts while the entry is saving. */
export function useRecordActivity<I, O>(
  send: (input: I) => Promise<O>,
  onSaved: (saved: O) => void,
) {
  const refresh = useRefreshActivities();
  return useMutation({
    mutationFn: send,
    onSuccess: async (saved) => {
      await refresh();
      onSaved(saved);
    },
  });
}

export type DeleteTarget = { ids: number[] } | { all: true };

/** `onDeleted` runs even if the caller unmounts, as it does once no rows are left. */
export function useDeleteActivities(
  path: "/trades" | "/income" | "/transfers",
  onDeleted: () => void,
) {
  const refresh = useRefreshActivities();
  return useMutation({
    mutationFn: (target: DeleteTarget) =>
      sendJson("DELETE", path, target, z.object({ deleted: z.number().int() })),
    onSuccess: async () => {
      await refresh();
      onDeleted();
    },
  });
}
