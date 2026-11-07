import type { ComponentProps } from "react";

const VARIANTS = {
  default: "bg-primary text-primary-foreground hover:bg-primary/80",
  secondary:
    "bg-secondary text-foreground hover:bg-[color-mix(in_oklch,var(--color-secondary),var(--color-foreground)_5%)]",
};

type Variant = keyof typeof VARIANTS;

/** Also used to style links as buttons. */
export function buttonClass(variant: Variant = "default"): string {
  return `inline-flex h-8 items-center rounded-lg px-2.5 text-sm font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50 ${VARIANTS[variant]}`;
}

type ButtonProps = Omit<ComponentProps<"button">, "className"> & { variant?: Variant };

export function Button({ variant, ...props }: ButtonProps) {
  return <button type="button" {...props} className={buttonClass(variant)} />;
}
