import { createFileRoute } from "@tanstack/react-router";
import { z } from "zod";
import { watchlistsQuery } from "@/api/watchlist";
import { WatchlistPage } from "@/features/watchlist/watchlist-page";

export const Route = createFileRoute("/watchlist")({
  validateSearch: z.object({ list: z.number().int().optional().catch(undefined) }),
  loader: ({ context }) => context.queryClient.ensureQueryData(watchlistsQuery),
  component: WatchlistPage,
});
