import type { ComponentProps, ReactNode } from "react";

export function Segmented({ label, children }: { label: string; children: ReactNode }) {
  return (
    <fieldset
      aria-label={label}
      className="flex w-fit max-w-full min-w-0 items-center gap-0.5 overflow-x-auto rounded-lg bg-secondary p-0.5"
    >
      {children}
    </fieldset>
  );
}

type SegmentProps = Omit<ComponentProps<"button">, "className"> & { active: boolean };

export function Segment({ active, ...props }: SegmentProps) {
  const tone = active
    ? "bg-primary text-primary-foreground"
    : "text-muted-foreground hover:text-foreground";
  return (
    <button
      type="button"
      aria-pressed={active}
      {...props}
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2.5 py-1 text-xs font-medium outline-none transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 [&_svg]:size-3.5 ${tone}`}
    />
  );
}
