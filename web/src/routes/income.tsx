import { createFileRoute } from "@tanstack/react-router";
import { IncomePage } from "@/features/income/income-page";

export const Route = createFileRoute("/income")({
  component: IncomePage,
});
