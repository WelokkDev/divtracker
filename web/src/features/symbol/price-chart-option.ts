import type { EChartsCoreOption } from "echarts/core";
import type { Bar } from "@/api/market";
import type { ChartTokens } from "@/hooks/use-chart-tokens";
import { formatPrice } from "@/lib/format";

export type ChartMode = "line" | "candle";

/** A candle needs a real open, high, and low. They are never made up from the close. */
export function hasCandle(bar: Bar): boolean {
  return bar.open !== null && bar.high !== null && bar.low !== null;
}

/** Shortens dates to the unit that suits the span of the series. */
function axisLabeler(first: string, last: string): (date: string) => string {
  const months =
    (Number(last.slice(0, 4)) - Number(first.slice(0, 4))) * 12 +
    (Number(last.slice(5, 7)) - Number(first.slice(5, 7)));
  if (months >= 30) {
    return (date) => date.slice(0, 4);
  }
  return months >= 4 ? (date) => date.slice(0, 7) : (date) => date.slice(5);
}

/** The first bar of each labelled period, so labels never repeat and few are laid out. */
function periodStarts(dates: string[], label: (date: string) => string): Set<number> {
  const starts = new Set<number>();
  let previous: string | null = null;
  dates.forEach((date, index) => {
    const current = label(date);
    if (current !== previous) {
      starts.add(index);
      previous = current;
    }
  });
  return starts;
}

function tooltipRow(label: string, value: string | null): string {
  const shown = value === null ? "Unavailable" : formatPrice(value);
  return `<div class="flex justify-between gap-4"><span class="text-muted-foreground">${label}</span><span class="tabular-nums">${shown}</span></div>`;
}

function tooltipHtml(bar: Bar, mode: ChartMode): string {
  const rows =
    mode === "candle"
      ? [
          tooltipRow("Open", bar.open),
          tooltipRow("High", bar.high),
          tooltipRow("Low", bar.low),
          tooltipRow("Close", bar.close),
        ]
      : [tooltipRow("Close", bar.close)];
  return `<div class="mb-1 text-muted-foreground">${bar.date}</div>${rows.join("")}`;
}

function series(bars: Bar[], mode: ChartMode, tokens: ChartTokens) {
  if (mode === "candle") {
    return {
      type: "candlestick",
      data: bars.map((bar) => [bar.open, bar.close, bar.low, bar.high].map(Number)),
      itemStyle: {
        color: tokens.positive,
        color0: tokens.negative,
        borderColor: tokens.positive,
        borderColor0: tokens.negative,
      },
      large: true,
      largeThreshold: 400,
    };
  }
  return {
    type: "line",
    data: bars.map((bar) => Number(bar.close)),
    showSymbol: false,
    lineStyle: { width: 1.6, color: tokens.foreground },
    itemStyle: { color: tokens.foreground },
    areaStyle: { color: tokens.foreground, opacity: 0.06 },
  };
}

export function priceChartOption(
  bars: Bar[],
  mode: ChartMode,
  tokens: ChartTokens,
): EChartsCoreOption {
  const dates = bars.map((bar) => bar.date);
  const label = axisLabeler(dates[0] ?? "", dates.at(-1) ?? "");
  const starts = periodStarts(dates, label);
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
    tooltip: {
      trigger: "axis",
      confine: true,
      axisPointer: {
        type: "cross",
        lineStyle: { color: tokens.muted, width: 1, type: "dashed" },
        crossStyle: { color: tokens.muted },
        label: {
          backgroundColor: tokens.card,
          borderColor: tokens.border,
          borderWidth: 1,
          color: tokens.foreground,
        },
      },
      backgroundColor: tokens.card,
      borderColor: tokens.border,
      borderWidth: 1,
      padding: [8, 10],
      textStyle: { color: tokens.foreground, fontSize: 12 },
      formatter: (params: unknown) => {
        const first = (Array.isArray(params) ? params[0] : params) as { dataIndex?: number };
        const bar = first.dataIndex === undefined ? undefined : bars[first.dataIndex];
        return bar ? tooltipHtml(bar, mode) : "";
      },
    },
    xAxis: {
      type: "category",
      data: dates,
      boundaryGap: mode === "candle",
      axisLine: { lineStyle: { color: tokens.border } },
      axisTick: { show: false },
      axisLabel: {
        color: tokens.muted,
        fontSize: 11,
        hideOverlap: true,
        interval: (index: number) => starts.has(index),
        formatter: label,
      },
      splitLine: { show: false },
    },
    yAxis: {
      type: "value",
      scale: true,
      position: "right",
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: tokens.muted, fontSize: 11 },
      splitLine: { lineStyle: { color: tokens.border, type: "dashed" } },
    },
    series: [series(bars, mode, tokens)],
  };
}
