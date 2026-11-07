import { createFileRoute } from "@tanstack/react-router";
import { DollarSign } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export const Route = createFileRoute("/income")({
  component: Page,
});

function Page() {
  return (
    <div className="space-y-4">
      <PageHeader title="Income" />
      <EmptyState
        icon={DollarSign}
        title="No portfolios yet"
        description="Import a broker file or add a trade first, then record income here."
      />
    </div>
  );
}
