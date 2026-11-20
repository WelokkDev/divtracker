import type { ComponentProps } from "react";

const VARIANTS = {
  default: "bg-primary text-primary-foreground hover:bg-primary/80",
  secondary:
    "bg-secondary text-foreground hover:bg-[color-mix(in_oklch,var(--color-secondary),var(--color-foreground)_5%)]",
  ghost: "text-muted-foreground hover:bg-secondary hover:text-foreground",
  destructive: "bg-negative/10 text-negative hover:bg-negative/20",
};

const SIZES = {
  default: "h-8 gap-1.5 px-2.5",
  icon: "size-8 justify-center",
};

type Variant = keyof typeof VARIANTS;
type Size = keyof typeof SIZES;

/** Also used to style links as buttons. */
export function buttonClass(variant: Variant = "default", size: Size = "default"): string {
  return `inline-flex shrink-0 items-center rounded-lg text-sm font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 ${SIZES[size]} ${VARIANTS[variant]}`;
}

type ButtonProps = Omit<ComponentProps<"button">, "className"> & { variant?: Variant; size?: Size };

export function Button({ variant, size, ...props }: ButtonProps) {
  return <button type="button" {...props} className={buttonClass(variant, size)} />;
}
