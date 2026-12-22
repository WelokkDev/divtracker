import { type ReactNode, useId } from "react";

type CardProps = {
  title: string;
  description?: string;
  action?: ReactNode;
  children: ReactNode;
};

export function Card({ title, description, action, children }: CardProps) {
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} className="space-y-3 rounded-xl border bg-card p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 id={titleId} className="text-sm font-medium">
            {title}
          </h2>
          {description && <p className="text-xs text-muted-foreground">{description}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
