import { type FormEvent, useState } from "react";
import { type Listing, useLookup } from "@/api/market";
import { SymbolLabel } from "@/components/symbol-label";
import { Button } from "@/components/ui/button";
import { ErrorText } from "@/components/ui/error-text";
import { Input } from "@/components/ui/input";
import { makeSymbolId } from "@/lib/symbol";

type SymbolPickerProps = {
  actionLabel: string;
  /** The listing being acted on, by symbol id, while its action runs. */
  pendingId?: string;
  error?: Error | null;
  /** Called as a lookup starts, to clear `error`. */
  onLookup?: () => void;
  onPick: (listing: Listing) => void;
};

/** Looks up an exact ticker and lists each currency it trades in. */
export function SymbolPicker({
  actionLabel,
  pendingId,
  error,
  onLookup,
  onPick,
}: SymbolPickerProps) {
  const [ticker, setTicker] = useState("");
  const lookup = useLookup();
  const symbol = ticker.trim().toUpperCase();

  function search(event: FormEvent) {
    event.preventDefault();
    onLookup?.();
    lookup.mutate(symbol);
  }

  return (
    <div className="space-y-2">
      <form onSubmit={search} className="flex max-w-sm gap-2">
        <Input
          aria-label="Ticker"
          placeholder="Exact ticker"
          autoComplete="off"
          spellCheck={false}
          value={ticker}
          onChange={(event) => setTicker(event.target.value)}
        />
        <Button type="submit" variant="secondary" disabled={symbol === "" || lookup.isPending}>
          {lookup.isPending ? "Looking up…" : "Look up"}
        </Button>
      </form>

      {lookup.data?.length === 0 && (
        <p className="text-sm text-muted-foreground">Nothing is listed as {lookup.variables}.</p>
      )}
      {lookup.data && lookup.data.length > 0 && (
        <ul className="max-w-sm divide-y rounded-lg border bg-card">
          {lookup.data.map((listing) => {
            const id = makeSymbolId(listing.symbol, listing.currency);
            return (
              <li key={id} className="flex items-center gap-3 px-3 py-2 text-sm">
                <SymbolLabel symbol={listing.symbol} currency={listing.currency} />
                <span className="min-w-0 flex-1 truncate text-muted-foreground">
                  {listing.name}
                </span>
                <Button
                  variant="secondary"
                  disabled={pendingId !== undefined}
                  onClick={() => onPick(listing)}
                >
                  {pendingId === id ? "…" : actionLabel}
                </Button>
              </li>
            );
          })}
        </ul>
      )}

      <ErrorText>{(error ?? lookup.error)?.message}</ErrorText>
    </div>
  );
}
