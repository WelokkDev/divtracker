import type { EChartsCoreOption } from "echarts/core";
import type { Bar } from "@/api/market";
import {
  axisLabel,
  categoryAxis,
  chartBase,
  hoveredIndex,
  tooltipBase,
  tooltipHtml,
  valueAxis,
} from "@/features/symbol/chart-base";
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

function price(value: string | null): string {
  return value === null ? "Unavailable" : formatPrice(value);
}

function barTooltip(bar: Bar, mode: ChartMode): string {
  return tooltipHtml(
    bar.date,
    mode === "candle"
      ? [
          ["Open", price(bar.open)],
          ["High", price(bar.high)],
          ["Low", price(bar.low)],
          ["Close", price(bar.close)],
        ]
      : [["Close", price(bar.close)]],
  );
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
    ...chartBase(tokens),
    tooltip: {
      ...tooltipBase(tokens),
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
      formatter: (params: unknown) => {
        const index = hoveredIndex(params);
        const bar = index === undefined ? undefined : bars[index];
        return bar ? barTooltip(bar, mode) : "";
      },
    },
    xAxis: {
      ...categoryAxis(tokens, dates),
      boundaryGap: mode === "candle",
      axisLabel: {
        ...axisLabel(tokens),
        hideOverlap: true,
        interval: (index: number) => starts.has(index),
        formatter: label,
      },
    },
    yAxis: { ...valueAxis(tokens), scale: true },
    series: [series(bars, mode, tokens)],
  };
}
