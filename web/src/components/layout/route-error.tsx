import { useQueryErrorResetBoundary } from "@tanstack/react-query";
import { type ErrorComponentProps, useRouter } from "@tanstack/react-router";
import { TriangleExclamationPoint } from "lucide-react";
import { ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

export function RouteError({ error, reset }: ErrorComponentProps) {
  const router = useRouter();
  const queryErrorReset = useQueryErrorResetBoundary();

  function retry() {
    queryErrorReset.reset();
    reset();
    void router.invalidate();
  }

  return (
    <div role="alert">
      <EmptyState
        icon={TriangleExclamationPoint}
        title="Something went wrong"
        description={
          error instanceof ApiError ? `HTTP ${error.status}: ${error.message}` : String(error)
        }
        action={<Button onClick={retry}>Try again</Button>}
      />
    </div>
  );
}
