import { Link } from "@tanstack/react-router";
import { Compass } from "lucide-react";
import { buttonClass } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

export function NotFound() {
  return (
    <EmptyState
      icon={Compass}
      title="Page not found"
      description="There is nothing at this address."
      action={
        <Link to="/holdings" className={buttonClass()}>
          Go to Holdings
        </Link>
      }
    />
  );
}
