import { createFileRoute } from "@tanstack/react-router";
import { HoldingsPage } from "@/features/holdings/holdings-page";

export const Route = createFileRoute("/holdings")({
  component: HoldingsPage,
});
