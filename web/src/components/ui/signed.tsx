import type { ReactNode } from "react";

/** Colours `children` by the sign of `value`, a decimal string. */
export function Signed({ value, children }: { value: string; children: ReactNode }) {
  const sign = Math.sign(Number(value));
  const tone = sign > 0 ? "text-positive" : sign < 0 ? "text-negative" : "text-muted-foreground";
  return <span className={tone}>{children}</span>;
}
