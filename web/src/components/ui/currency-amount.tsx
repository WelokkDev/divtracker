import { Unavailable } from "@/components/ui/unavailable";
import { formatMoney } from "@/lib/format";

type CurrencyAmountProps = { value: string | null; currency: string | null };

export function CurrencyAmount({ value, currency }: CurrencyAmountProps) {
  if (value === null) {
    return <Unavailable />;
  }
  return (
    <>
      {formatMoney(value)} <span className="text-xs text-muted-foreground">{currency}</span>
    </>
  );
}
