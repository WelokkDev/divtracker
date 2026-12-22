import type { LucideIcon } from "lucide-react";

type BadgeProps = { icon: LucideIcon; label: string; title: string };

export function Badge({ icon: Icon, label, title }: BadgeProps) {
  return (
    <span
      title={title}
      className="inline-flex items-center gap-1 rounded-md bg-negative/10 px-1.5 py-0.5 text-xs whitespace-nowrap text-negative"
    >
      <Icon aria-hidden="true" className="size-3" />
      {label}
      <span className="sr-only">: {title}</span>
    </span>
  );
}
