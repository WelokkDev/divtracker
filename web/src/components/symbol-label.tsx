export function SymbolLabel({ symbol, currency }: { symbol: string; currency: string }) {
  return (
    <span className="whitespace-nowrap">
      <span className="font-medium">{symbol}</span>{" "}
      <span className="text-xs text-muted-foreground">{currency}</span>
    </span>
  );
}
