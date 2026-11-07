import { createFileRoute } from "@tanstack/react-router";
import { Upload } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export const Route = createFileRoute("/import")({
  component: Page,
});

function Page() {
  return (
    <div className="space-y-4">
      <PageHeader title="Import" />
      <EmptyState
        icon={Upload}
        title="No imports yet"
        description="Upload a broker CSV export to add your trades and income."
      />
    </div>
  );
}
