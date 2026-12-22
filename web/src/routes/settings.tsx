import { createFileRoute } from "@tanstack/react-router";
import { PageHeader } from "@/components/layout/page-header";
import { PortfoliosCard } from "@/features/settings/portfolios-card";
import { ThemePicker } from "@/features/settings/theme-picker";

export const Route = createFileRoute("/settings")({
  component: SettingsPage,
});

function SettingsPage() {
  return (
    <div className="max-w-3xl space-y-4">
      <PageHeader title="Settings" />
      <PortfoliosCard />
      <ThemePicker />
    </div>
  );
}
