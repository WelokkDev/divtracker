import { HandCoins } from "lucide-react";
import { type ReactNode, useMemo } from "react";
import { type Instrument, type Payment, useDividends } from "@/api/market";
import { Chart } from "@/components/chart";
import { Change } from "@/components/ui/change";
import { EmptyState } from "@/components/ui/empty-state";
import { Unavailable } from "@/components/ui/unavailable";
import { Value } from "@/components/ui/value";
import { CardError, CardSkeleton } from "@/features/symbol/card-states";
import { dividendChartOption } from "@/features/symbol/dividend-chart-option";
import { DividendTable } from "@/features/symbol/dividend-table";
import { PerShare } from "@/features/symbol/per-share";
import { useChartTokens } from "@/hooks/use-chart-tokens";
import { formatPercent, formatPerShare } from "@/lib/format";

function Stat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm font-semibold tabular-nums">{children}</dd>
    </div>
  );
}

function Latest({ payment, currency }: { payment: Payment; currency: string }) {
  return (
    <>
      <PerShare payment={payment} currency={currency} />{" "}
      <span className="text-xs font-normal">
        <Change value={payment.change} />
      </span>
      <span className="block text-xs font-normal text-muted-foreground">{payment.ex_date}</span>
    </>
  );
}

export function DividendCard({ instrument }: { instrument: Instrument }) {
  const dividends = useDividends(instrument.symbol_id);
  const tokens = useChartTokens();
  const data = dividends.data;
  const years = data?.years;
  const option = useMemo(
    () => (years ? dividendChartOption(years, tokens) : null),
    [years, tokens],
  );
  const latest = data?.payments[0];

  return (
    <section className="space-y-3 rounded-xl border bg-card p-4">
      <div>
        <h2 className="text-sm font-medium">Dividends</h2>
        <p className="text-xs text-muted-foreground">
          Stored payments per share, by ex-date, adjusted for splits.
        </p>
      </div>

      {dividends.isError ? (
        <CardError
          icon={HandCoins}
          title="Dividends unavailable"
          error={dividends.error}
          onRetry={() => void dividends.refetch()}
        />
      ) : data === undefined ? (
        <CardSkeleton />
      ) : latest === undefined ? (
        <EmptyState
          icon={HandCoins}
          title="No stored dividends"
          description="No dividends are stored for this instrument."
        />
      ) : (
        <>
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <Stat label="TTM yield">
              <Value value={instrument.ttm_yield} format={formatPercent} />
            </Stat>
            <Stat label="TTM paid">
              <Value value={instrument.ttm_paid} format={formatPerShare} />
            </Stat>
            <Stat label="Frequency">{data.frequency ?? <Unavailable />}</Stat>
            <Stat label="Pattern">{data.pattern ?? <Unavailable />}</Stat>
            <Stat label="Latest">
              <Latest payment={latest} currency={instrument.currency} />
            </Stat>
          </dl>
          {option ? (
            <Chart
              option={option}
              label={`${instrument.symbol} ${instrument.currency} dividends by year`}
            />
          ) : (
            <p className="text-xs text-muted-foreground">
              Payments are in more than one currency, so they are not totalled by year.
            </p>
          )}
          <DividendTable payments={data.payments} currency={instrument.currency} />
        </>
      )}
    </section>
  );
}
