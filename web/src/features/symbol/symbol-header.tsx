import type { Instrument } from "@/api/market";
import { Signed } from "@/components/ui/signed";
import { Unavailable } from "@/components/ui/unavailable";
import { formatPercent, formatPrice } from "@/lib/format";

export function SymbolHeader({ instrument }: { instrument: Instrument }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0 space-y-1">
        <h1 className="text-xl font-semibold">
          {instrument.symbol}{" "}
          <span className="text-sm font-normal text-muted-foreground">{instrument.currency}</span>
        </h1>
        <p className="truncate text-sm text-muted-foreground">
          {instrument.display_name ?? <Unavailable />}
        </p>
      </div>
      <div className="text-right tabular-nums">
        <p className="text-xl font-semibold">
          {instrument.price === null ? <Unavailable /> : formatPrice(instrument.price)}
        </p>
        <p className="text-sm">
          {instrument.change_pct === null ? (
            <Unavailable />
          ) : (
            <Signed value={instrument.change_pct}>{formatPercent(instrument.change_pct)}</Signed>
          )}
        </p>
      </div>
    </div>
  );
}
