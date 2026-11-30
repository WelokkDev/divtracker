import type { EChartsCoreOption } from "echarts/core";
import type { DividendYear } from "@/api/market";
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
import { formatPerShare } from "@/lib/format";

function yearLabel(year: DividendYear): string {
  return year.to_date ? `${year.year} YTD` : year.year;
}

/** Totals per calendar year. The current year is faded because it is not over. */
export function dividendChartOption(years: DividendYear[], tokens: ChartTokens): EChartsCoreOption {
  return {
    ...chartBase(tokens),
    tooltip: {
      ...tooltipBase(tokens),
      axisPointer: { type: "shadow", shadowStyle: { color: tokens.border, opacity: 0.5 } },
      formatter: (params: unknown) => {
        const index = hoveredIndex(params);
        const year = index === undefined ? undefined : years[index];
        if (!year) {
          return "";
        }
        return tooltipHtml(yearLabel(year), [
          ["Total", formatPerShare(year.total)],
          ["Payments", String(year.payments)],
        ]);
      },
    },
    xAxis: {
      ...categoryAxis(tokens, years.map(yearLabel)),
      axisLabel: { ...axisLabel(tokens), hideOverlap: true },
    },
    yAxis: { ...valueAxis(tokens), min: 0 },
    series: [
      {
        type: "bar",
        barMaxWidth: 26,
        data: years.map((year) => ({
          value: Number(year.total),
          itemStyle: { color: tokens.foreground, opacity: year.to_date ? 0.35 : 0.85 },
        })),
      },
    ],
  };
}
