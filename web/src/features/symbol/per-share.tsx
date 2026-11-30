import type { Payment } from "@/api/market";
import { formatPerShare } from "@/lib/format";

/** A payment's amount, labelled with its currency when that is not the instrument's. */
export function PerShare({ payment, currency }: { payment: Payment; currency: string }) {
  return (
    <>
      {formatPerShare(payment.amount)}
      {payment.currency !== currency && (
        <span className="ml-1 text-xs font-normal text-muted-foreground">{payment.currency}</span>
      )}
    </>
  );
}
