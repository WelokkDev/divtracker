import type { ReactNode } from "react";

/** Styles a link as a tab, so each tab is a URL. */
export function tabClass(active: boolean): string {
  const tone = active
    ? "border-primary font-medium"
    : "border-transparent text-muted-foreground hover:text-foreground";
  return `flex shrink-0 items-center gap-2 border-b-2 px-3 py-2 text-sm whitespace-nowrap transition-colors ${tone}`;
}

export function TabNav({ label, children }: { label: string; children: ReactNode }) {
  return (
    <nav aria-label={label} className="-mb-px flex min-w-0 flex-1 overflow-x-auto">
      {children}
    </nav>
  );
}
