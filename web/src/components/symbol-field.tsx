import { X } from "lucide-react";
import type { Listing } from "@/api/market";
import { SymbolLabel } from "@/components/symbol-label";
import { SymbolPicker } from "@/components/symbol-picker";
import { Button } from "@/components/ui/button";

type SymbolFieldProps = { listing: Listing | null; onChange: (listing: Listing | null) => void };

export function SymbolField({ listing, onChange }: SymbolFieldProps) {
  if (!listing) {
    return <SymbolPicker actionLabel="Choose" onPick={onChange} />;
  }
  return (
    <div className="flex items-center gap-2 text-sm">
      <SymbolLabel symbol={listing.symbol} currency={listing.currency} />
      <span className="min-w-0 truncate text-muted-foreground">{listing.name}</span>
      <Button variant="ghost" size="icon" aria-label="Change symbol" onClick={() => onChange(null)}>
        <X aria-hidden="true" />
      </Button>
    </div>
  );
}
