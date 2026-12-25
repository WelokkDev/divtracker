import type { ComponentProps } from "react";

export function Select(props: Omit<ComponentProps<"select">, "className">) {
  return (
    <select
      {...props}
      className="h-8 shrink-0 rounded-lg border bg-background px-2 text-sm text-foreground outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
    />
  );
}
