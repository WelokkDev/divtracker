import { createFileRoute, notFound } from "@tanstack/react-router";
import { z } from "zod";
import { ApiError } from "@/api/client";
import { instrumentQuery } from "@/api/market";
import { InstrumentNotFound, SymbolPage } from "@/features/symbol/symbol-page";

export const Route = createFileRoute("/symbols/$symbolId")({
  validateSearch: z.object({ tab: z.enum(["actions"]).optional().catch(undefined) }),
  loader: async ({ context, params }) => {
    try {
      await context.queryClient.ensureQueryData(instrumentQuery(params.symbolId));
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        throw notFound();
      }
      throw error;
    }
  },
  notFoundComponent: InstrumentNotFound,
  component: SymbolRoute,
});

function SymbolRoute() {
  const { symbolId } = Route.useParams();
  const { tab } = Route.useSearch();
  return <SymbolPage key={symbolId} symbolId={symbolId} tab={tab ?? "overview"} />;
}
