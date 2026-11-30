import { BarChart, CandlestickChart, LineChart } from "echarts/charts";
import { AxisPointerComponent, GridComponent, TooltipComponent } from "echarts/components";
import { type EChartsCoreOption, type EChartsType, init, use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useEffectEvent, useRef } from "react";

use([
  BarChart,
  LineChart,
  CandlestickChart,
  GridComponent,
  TooltipComponent,
  AxisPointerComponent,
  CanvasRenderer,
]);

type ChartProps = {
  option: EChartsCoreOption;
  label: string;
  onHover?: (index: number | null) => void;
};

export function Chart({ option, label, onHover }: ChartProps) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<EChartsType | null>(null);
  const hover = useEffectEvent((index: number | null) => onHover?.(index));

  useEffect(() => {
    if (!host.current) {
      return;
    }
    const instance = init(host.current);
    chart.current = instance;
    instance.on("updateAxisPointer", (params) => {
      const { axesInfo } = params as { axesInfo?: { value?: number }[] };
      hover(axesInfo?.[0]?.value ?? null);
    });
    instance.getZr().on("globalout", () => hover(null));
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(host.current);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    chart.current?.setOption(option, { notMerge: true });
  }, [option]);

  return (
    <div
      ref={host}
      role="img"
      aria-label={label}
      className="h-64 w-full min-w-0 overflow-hidden sm:h-80"
    />
  );
}
