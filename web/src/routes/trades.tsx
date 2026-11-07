import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowLeftRight } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export const Route = createFileRoute("/trades")({
  component: Page,
});

function Page() {
  return (
    <div className="space-y-4">
      <PageHeader title="Trade Ledger" />
      <EmptyState
        icon={ArrowLeftRight}
        title="No trades yet"
        description={<Link to="/import">Import a CSV file to get started</Link>}
      />
    </div>
  );
}
