import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Compass } from "lucide-react";
import { instrumentQuery } from "@/api/market";
import { buttonClass } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { DividendCard } from "@/features/symbol/dividend-card";
import { PriceCard } from "@/features/symbol/price-card";
import { SymbolHeader } from "@/features/symbol/symbol-header";

export function SymbolPage({ symbolId }: { symbolId: string }) {
  const { data: instrument } = useSuspenseQuery(instrumentQuery(symbolId));
  return (
    <div className="space-y-4">
      <SymbolHeader instrument={instrument} />
      <PriceCard instrument={instrument} />
      <DividendCard instrument={instrument} />
    </div>
  );
}

export function InstrumentNotFound() {
  return (
    <EmptyState
      icon={Compass}
      title="Instrument not found"
      description="Nothing is tracked under this symbol."
      action={
        <Link to="/watchlist" className={buttonClass()}>
          Go to Watchlists
        </Link>
      }
    />
  );
}
