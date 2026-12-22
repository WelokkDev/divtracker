import { Link } from "@tanstack/react-router";
import type { InstrumentRef } from "@/api/market";
import { SymbolLabel } from "@/components/symbol-label";

type SymbolLinkProps = { instrument: InstrumentRef & { active?: boolean } };

export function SymbolLink({ instrument }: SymbolLinkProps) {
  return (
    <Link
      to="/symbols/$symbolId"
      params={{ symbolId: instrument.symbol_id }}
      className="underline-offset-4 hover:underline"
    >
      <SymbolLabel symbol={instrument.symbol} currency={instrument.currency} />
      {instrument.active === false && (
        <span className="ml-1 text-xs text-muted-foreground">inactive</span>
      )}
    </Link>
  );
}
