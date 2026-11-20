import { type FormEvent, useState } from "react";
import { ApiError } from "@/api/client";
import { type Listing, useLookup } from "@/api/market";
import { useAddItem } from "@/api/watchlist";
import { SymbolLabel } from "@/components/symbol-label";
import { Button } from "@/components/ui/button";
import { ErrorText } from "@/components/ui/error-text";
import { Input } from "@/components/ui/input";
import { makeSymbolId } from "@/lib/symbol";

export function AddSymbol({ watchlistId }: { watchlistId: number }) {
  const [ticker, setTicker] = useState("");
  const lookup = useLookup();
  const add = useAddItem(watchlistId);
  const symbol = ticker.trim().toUpperCase();

  function search(event: FormEvent) {
    event.preventDefault();
    add.reset();
    lookup.mutate(symbol);
  }

  function addListing(listing: Listing) {
    add.mutate(makeSymbolId(listing.symbol, listing.currency), {
      onSuccess: () => {
        setTicker("");
        lookup.reset();
      },
    });
  }

  const error = add.error ?? lookup.error;
  return (
    <div className="space-y-2">
      <form onSubmit={search} className="flex max-w-sm gap-2">
        <Input
          aria-label="Ticker"
          placeholder="Exact ticker, e.g. MAPL"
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
                  disabled={add.isPending}
                  onClick={() => addListing(listing)}
                >
                  {add.isPending && add.variables === id ? "Adding…" : "Add"}
                </Button>
              </li>
            );
          })}
        </ul>
      )}

      <ErrorText>
        {error instanceof ApiError && error.status === 409
          ? "Already on this watchlist."
          : error?.message}
      </ErrorText>
    </div>
  );
}
