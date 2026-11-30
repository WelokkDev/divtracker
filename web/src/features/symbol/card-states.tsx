import type { LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

type CardErrorProps = {
  icon: LucideIcon;
  title: string;
  error: Error;
  onRetry: () => void;
};

export function CardError({ icon, title, error, onRetry }: CardErrorProps) {
  return (
    <EmptyState
      icon={icon}
      title={title}
      description={error.message}
      action={<Button onClick={onRetry}>Try again</Button>}
    />
  );
}

export function CardSkeleton() {
  return <div className="h-64 animate-pulse rounded-lg bg-secondary sm:h-80" />;
}
