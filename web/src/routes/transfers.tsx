import { createFileRoute } from "@tanstack/react-router";
import { ArrowDownUp } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export const Route = createFileRoute("/transfers")({
  component: Page,
});

function Page() {
  return (
    <div className="space-y-4">
      <PageHeader
        title="Securities Transfers"
        description="Shares moved into or out of a portfolio without a purchase or a sale."
      />
      <EmptyState
        icon={ArrowDownUp}
        title="No portfolios yet"
        description="Import a broker file or add a trade first, then record transfers here."
      />
    </div>
  );
}
