import { useState } from "react";
import { useAddItem } from "@/api/watchlist";
import { SymbolPicker } from "@/components/symbol-picker";
import { makeSymbolId } from "@/lib/symbol";

export function AddSymbol({ watchlistId }: { watchlistId: number }) {
  const add = useAddItem(watchlistId);
  const [round, setRound] = useState(0);
  return (
    <SymbolPicker
      key={round}
      actionLabel="Add"
      pendingId={add.isPending ? add.variables : undefined}
      error={add.error}
      onLookup={add.reset}
      onPick={(listing) =>
        add.mutate(makeSymbolId(listing.symbol, listing.currency), {
          onSuccess: () => {
            add.reset();
            setRound(round + 1);
          },
        })
      }
    />
  );
}
