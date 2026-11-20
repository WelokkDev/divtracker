import { useProvider } from "@/api/market";

export function DemoBanner() {
  const provider = useProvider();
  if (!provider.data?.synthetic) {
    return null;
  }
  return (
    <p className="border-b bg-secondary px-4 py-2 text-center text-xs text-muted-foreground">
      Demo data. Prices are synthetic until you plug in your own market data provider.
    </p>
  );
}
