import type { ReactNode } from "react";

export function ErrorText({ children }: { children: ReactNode }) {
  if (!children) {
    return null;
  }
  return (
    <p role="alert" className="text-sm text-negative">
      {children}
    </p>
  );
}
