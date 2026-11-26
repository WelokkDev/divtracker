import { ChartCandlestick, ChartLine } from "lucide-react";
import { useMemo, useState } from "react";
import { type Bar, type HistoryPeriod, type Instrument, useHistory } from "@/api/market";
import { Chart } from "@/components/chart";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Segment, Segmented } from "@/components/ui/segmented";
import { Unavailable } from "@/components/ui/unavailable";
import { type ChartMode, hasCandle, priceChartOption } from "@/features/symbol/price-chart-option";
import { RangeControls } from "@/features/symbol/range-controls";
import { useChartTokens } from "@/hooks/use-chart-tokens";
import { formatPrice } from "@/lib/format";

function Readout({ bar, mode, hovered }: { bar: Bar; mode: ChartMode; hovered: boolean }) {
  const cells: [string, string | null][] =
    mode === "candle"
      ? [
          ["O", bar.open],
          ["H", bar.high],
          ["L", bar.low],
          ["C", bar.close],
        ]
      : [["Close", bar.close]];
  return (
    <div>
      <p className="text-xs text-muted-foreground">
        {bar.date} · {hovered ? "selected" : "latest in period"}
      </p>
      <div className="flex flex-wrap items-baseline gap-x-4 text-sm font-semibold tabular-nums">
        {cells.map(([label, value]) => (
          <span key={label}>
            <span className="mr-1 text-xs font-normal text-muted-foreground">{label}</span>
            {value === null ? <Unavailable /> : formatPrice(value)}
          </span>
        ))}
      </div>
    </div>
  );
}

export function PriceCard({ instrument }: { instrument: Instrument }) {
  const [period, setPeriod] = useState<HistoryPeriod>({ range: "1Y" });
  const [mode, setMode] = useState<ChartMode>("line");
  const [hovered, setHovered] = useState<number | null>(null);
  const history = useHistory(instrument.symbol_id, period);
  const tokens = useChartTokens();

  const rows = history.data;
  const bars = useMemo(
    () => (mode === "candle" ? (rows ?? []).filter(hasCandle) : (rows ?? [])),
    [rows, mode],
  );
  const option = useMemo(() => priceChartOption(bars, mode, tokens), [bars, mode, tokens]);
  const skipped = (rows?.length ?? 0) - bars.length;
  const shown = (hovered === null ? undefined : bars[hovered]) ?? bars.at(-1);

  return (
    <section className="space-y-3 rounded-xl border bg-card p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-medium">Price history</h2>
          <p className="text-xs text-muted-foreground">Stored daily closes.</p>
        </div>
        <Segmented label="Chart type">
          <Segment active={mode === "line"} onClick={() => setMode("line")}>
            <ChartLine aria-hidden="true" />
            Line
          </Segment>
          <Segment active={mode === "candle"} onClick={() => setMode("candle")}>
            <ChartCandlestick aria-hidden="true" />
            Candle
          </Segment>
        </Segmented>
      </div>

      <RangeControls period={period} onChange={setPeriod} />
      {shown && <Readout bar={shown} mode={mode} hovered={hovered !== null} />}

      {history.isError ? (
        <EmptyState
          icon={ChartLine}
          title="Price history unavailable"
          description={history.error.message}
          action={<Button onClick={() => void history.refetch()}>Try again</Button>}
        />
      ) : rows === undefined ? (
        <div className="h-64 animate-pulse rounded-lg bg-secondary sm:h-80" />
      ) : bars.length === 0 ? (
        <EmptyState
          icon={ChartLine}
          title={rows.length > 0 ? "No candles for this period" : "No stored price history"}
          description={
            rows.length > 0
              ? "The stored bars for this period have no open, high, and low."
              : "No stored bars fall inside this period."
          }
        />
      ) : (
        <>
          <Chart
            option={option}
            label={`${instrument.symbol} ${instrument.currency} price history`}
            onHover={setHovered}
          />
          {skipped > 0 && (
            <p className="text-xs text-muted-foreground">
              {skipped} {skipped === 1 ? "bar has" : "bars have"} no open, high, and low, so{" "}
              {skipped === 1 ? "it is" : "they are"} left out.
            </p>
          )}
        </>
      )}
    </section>
  );
}
