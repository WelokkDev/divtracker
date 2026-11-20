import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { decimal, getJson, sendDelete, sendJson } from "@/api/client";

const watchlistSchema = z.object({
  id: z.number().int(),
  name: z.string(),
  item_count: z.number().int(),
});

const itemSchema = z.object({
  symbol_id: z.string(),
  symbol: z.string(),
  currency: z.enum(["USD", "CAD"]),
  display_name: z.string().nullable(),
  price: decimal.nullable(),
  change_pct: decimal.nullable(),
});

export type Watchlist = z.infer<typeof watchlistSchema>;
export type WatchlistItem = z.infer<typeof itemSchema>;

const LISTS_KEY = ["watchlists"] as const;
const itemsKey = (watchlistId: number) => ["watchlists", watchlistId, "items"] as const;

export const watchlistsQuery = queryOptions({
  queryKey: LISTS_KEY,
  queryFn: () => getJson("/watchlists", z.array(watchlistSchema)),
});

export function useWatchlistItems(watchlistId: number) {
  return useQuery({
    queryKey: itemsKey(watchlistId),
    queryFn: () => getJson(`/watchlists/${watchlistId}/items`, z.array(itemSchema)),
  });
}

function useRefresh() {
  const queryClient = useQueryClient();
  return (watchlistId?: number) =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: LISTS_KEY, exact: true }),
      watchlistId === undefined
        ? undefined
        : queryClient.invalidateQueries({ queryKey: itemsKey(watchlistId) }),
    ]);
}

export function useCreateWatchlist() {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (name: string) => sendJson("POST", "/watchlists", { name }, watchlistSchema),
    onSuccess: () => refresh(),
  });
}

export function useRenameWatchlist() {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: ({ id, name }: { id: number; name: string }) =>
      sendJson("PUT", `/watchlists/${id}`, { name }, watchlistSchema),
    onSuccess: () => refresh(),
  });
}

export function useDeleteWatchlist() {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (id: number) => sendDelete(`/watchlists/${id}`),
    onSuccess: () => refresh(),
  });
}

export function useAddItem(watchlistId: number) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (symbolId: string) =>
      sendJson("POST", `/watchlists/${watchlistId}/items`, { symbol_id: symbolId }, itemSchema),
    onSuccess: () => refresh(watchlistId),
  });
}

export function useRemoveItem(watchlistId: number) {
  const queryClient = useQueryClient();
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (symbolId: string) =>
      sendDelete(`/watchlists/${watchlistId}/items/${encodeURIComponent(symbolId)}`),
    onMutate: async (symbolId) => {
      await queryClient.cancelQueries({ queryKey: itemsKey(watchlistId) });
      queryClient.setQueryData<WatchlistItem[]>(itemsKey(watchlistId), (items) =>
        items?.filter((item) => item.symbol_id !== symbolId),
      );
      queryClient.setQueryData<Watchlist[]>(LISTS_KEY, (lists) =>
        lists?.map((list) =>
          list.id === watchlistId
            ? { ...list, item_count: Math.max(0, list.item_count - 1) }
            : list,
        ),
      );
    },
    onSettled: () => refresh(watchlistId),
  });
}
