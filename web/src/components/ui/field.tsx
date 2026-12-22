import { type ReactNode, useId } from "react";

type FieldProps = { label: string; children: (id: string) => ReactNode };

export function Field({ label, children }: FieldProps) {
  const id = useId();
  return (
    <div className="min-w-0 space-y-1">
      <label htmlFor={id} className="block text-xs text-muted-foreground">
        {label}
      </label>
      {children(id)}
    </div>
  );
}
