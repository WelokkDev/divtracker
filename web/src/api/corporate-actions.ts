import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { decimal, getJson, plainDate, sendEmpty } from "@/api/client";

const splitSchema = z.object({
  id: z.number().int(),
  ex_date: plainDate,
  old_shares: decimal,
  new_shares: decimal,
  establishment: z.enum(["automatic", "resolution", "manual"]),
  reported_by: z.string().nullable(),
  recorded_on: plainDate,
});

const conflictSchema = z.object({
  id: z.number().int(),
  ex_date: plainDate,
  old_shares: decimal,
  new_shares: decimal,
  reported_by: z.string(),
  reported_on: plainDate,
});

const corporateActionsSchema = z.object({
  splits: z.array(splitSchema),
  conflicts: z.array(conflictSchema),
  provider_reports_splits: z.boolean(),
});

export type Split = z.infer<typeof splitSchema>;
export type Conflict = z.infer<typeof conflictSchema>;
export type SplitInput = { ex_date: string; old_shares: string; new_shares: string };
export type Resolution = "keep_current" | "use_reported";

const path = (symbolId: string) => `/instruments/${encodeURIComponent(symbolId)}/corporate-actions`;
const actionsKey = (symbolId: string) => ["instruments", symbolId, "corporate-actions"] as const;

export function useCorporateActions(symbolId: string) {
  return useQuery({
    queryKey: actionsKey(symbolId),
    queryFn: () => getJson(path(symbolId), corporateActionsSchema),
  });
}

/** Also refreshes the price history, which the server fetches again on the new share basis. */
export function useEnterSplit(symbolId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (split: SplitInput) => sendEmpty("POST", path(symbolId), split),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: actionsKey(symbolId) }),
        queryClient.invalidateQueries({ queryKey: ["market", "history", symbolId] }),
      ]),
  });
}

export function useRemoveSplit(symbolId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (splitId: number) => sendEmpty("DELETE", `${path(symbolId)}/${splitId}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: actionsKey(symbolId) }),
  });
}

export function useResolveConflict(symbolId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, resolution }: { id: number; resolution: Resolution }) =>
      sendEmpty("POST", `${path(symbolId)}/conflicts/${id}`, { resolution }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: actionsKey(symbolId) }),
  });
}
