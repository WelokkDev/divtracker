import { createFileRoute, notFound } from "@tanstack/react-router";
import { ApiError } from "@/api/client";
import { instrumentQuery } from "@/api/market";
import { InstrumentNotFound, SymbolPage } from "@/features/symbol/symbol-page";

export const Route = createFileRoute("/symbols/$symbolId")({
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
  return <SymbolPage key={symbolId} symbolId={symbolId} />;
}
