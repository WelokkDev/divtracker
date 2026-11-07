import { createFileRoute } from "@tanstack/react-router";
import { Bookmark } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export const Route = createFileRoute("/watchlist")({
  component: Page,
});

function Page() {
  return (
    <div className="space-y-4">
      <PageHeader title="Watchlists" />
      <EmptyState
        icon={Bookmark}
        title="No watchlists"
        description="Create a watchlist to start tracking symbols."
      />
    </div>
  );
}
