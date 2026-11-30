import type { ChartTokens } from "@/hooks/use-chart-tokens";

/** The frame every chart on the symbol page shares. */
export function chartBase(tokens: ChartTokens) {
  return {
    animation: false,
    backgroundColor: "transparent",
    textStyle: { fontFamily: tokens.font },
    grid: {
      top: 12,
      right: 8,
      bottom: 24,
      left: 8,
      outerBoundsMode: "same",
      outerBoundsContain: "axisLabel",
    },
  };
}

export function tooltipBase(tokens: ChartTokens) {
  return {
    trigger: "axis",
    confine: true,
    backgroundColor: tokens.card,
    borderColor: tokens.border,
    borderWidth: 1,
    padding: [8, 10],
    textStyle: { color: tokens.foreground, fontSize: 12 },
  };
}

export function axisLabel(tokens: ChartTokens) {
  return { color: tokens.muted, fontSize: 11 };
}

export function categoryAxis(tokens: ChartTokens, data: string[]) {
  return {
    type: "category",
    data,
    axisLine: { lineStyle: { color: tokens.border } },
    axisTick: { show: false },
    splitLine: { show: false },
  };
}

export function valueAxis(tokens: ChartTokens) {
  return {
    type: "value",
    position: "right",
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: axisLabel(tokens),
    splitLine: { lineStyle: { color: tokens.border, type: "dashed" } },
  };
}

/** The index of the hovered item in a tooltip formatter's params. */
export function hoveredIndex(params: unknown): number | undefined {
  const first = (Array.isArray(params) ? params[0] : params) as { dataIndex?: number } | undefined;
  return first?.dataIndex;
}

/** Tooltip markup: a muted title over label and value rows. */
export function tooltipHtml(title: string, rows: [label: string, value: string][]): string {
  const body = rows
    .map(
      ([label, value]) =>
        `<div class="flex justify-between gap-4"><span class="text-muted-foreground">${label}</span><span class="tabular-nums">${value}</span></div>`,
    )
    .join("");
  return `<div class="mb-1 text-muted-foreground">${title}</div>${body}`;
}
