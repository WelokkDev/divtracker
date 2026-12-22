import type { InstrumentDetail } from "@/api/market";
import { Change } from "@/components/ui/change";
import { Unavailable } from "@/components/ui/unavailable";
import { Value } from "@/components/ui/value";
import { formatMoney } from "@/lib/format";

export function SymbolHeader({ instrument }: { instrument: InstrumentDetail }) {
  const listing = [instrument.profile?.exchange, instrument.profile?.asset_type].filter(Boolean);
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0 space-y-1">
        <h1 className="text-xl font-semibold">
          {instrument.symbol}{" "}
          <span className="text-sm font-normal text-muted-foreground">{instrument.currency}</span>
        </h1>
        <p className="truncate text-sm text-muted-foreground">
          {instrument.display_name ?? <Unavailable />}
          {listing.length > 0 && ` · ${listing.join(" · ")}`}
        </p>
      </div>
      <div className="text-right tabular-nums">
        <p className="text-xl font-semibold">
          <Value value={instrument.price} format={formatMoney} />
        </p>
        <p className="text-sm">
          <Change value={instrument.change_pct} />
        </p>
      </div>
    </div>
  );
}
