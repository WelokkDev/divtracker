import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";

export function NeedsAccount({ children }: { children: ReactNode }) {
  return (
    <p className="text-sm text-muted-foreground">
      {children}{" "}
      <Link to="/settings" className="underline underline-offset-4">
        Create one in Settings
      </Link>{" "}
      first.
    </p>
  );
}
