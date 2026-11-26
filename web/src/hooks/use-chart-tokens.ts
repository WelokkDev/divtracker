import { useMemo } from "react";
import { useTheme } from "@/hooks/use-theme";

function readTokens() {
  const css = getComputedStyle(document.documentElement);
  const color = (name: string) => css.getPropertyValue(`--color-${name}`).trim();
  return {
    foreground: color("foreground"),
    muted: color("muted-foreground"),
    border: color("border"),
    card: color("card"),
    positive: color("positive"),
    negative: color("negative"),
    font: getComputedStyle(document.body).fontFamily,
  };
}

export type ChartTokens = ReturnType<typeof readTokens>;

/** Theme colors as values, because a canvas cannot read CSS variables. */
export function useChartTokens(): ChartTokens {
  const { dark } = useTheme();
  // biome-ignore lint/correctness/useExhaustiveDependencies: the theme changes what is read
  return useMemo(readTokens, [dark]);
}
