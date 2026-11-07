import { createFileRoute, Link } from "@tanstack/react-router";
import { Briefcase } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export const Route = createFileRoute("/holdings")({
  component: Page,
});

function Page() {
  return (
    <div className="space-y-4">
      <PageHeader title="Holdings" />
      <EmptyState
        icon={Briefcase}
        title="No open positions"
        description={<Link to="/import">Import trades to get started</Link>}
      />
    </div>
  );
}
