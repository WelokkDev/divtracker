import { createFileRoute } from "@tanstack/react-router";
import { TradesPage } from "@/features/trades/trades-page";

export const Route = createFileRoute("/trades")({
  component: TradesPage,
});
