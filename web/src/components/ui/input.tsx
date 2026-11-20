import type { ComponentProps } from "react";

export function Input(props: Omit<ComponentProps<"input">, "className">) {
  return (
    <input
      {...props}
      className="h-8 w-full min-w-0 rounded-lg border bg-background px-2.5 text-sm outline-none transition-colors placeholder:text-muted-foreground focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-50"
    />
  );
}
