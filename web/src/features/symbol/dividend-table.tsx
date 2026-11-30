import type { Payment } from "@/api/market";
import { Change } from "@/components/ui/change";
import { Unavailable } from "@/components/ui/unavailable";
import { PerShare } from "@/features/symbol/per-share";

type DividendTableProps = {
  payments: Payment[];
  currency: string;
};

/** Every stored payment, newest first. */
export function DividendTable({ payments, currency }: DividendTableProps) {
  const showPaid = payments.some((payment) => payment.pay_date !== null);
  return (
    <div className="max-h-80 overflow-y-auto rounded-lg border">
      <table className="w-full text-sm">
        <thead className="sticky top-0 border-b bg-card text-xs text-muted-foreground">
          <tr>
            <th scope="col" className="px-3 py-2 text-left font-medium">
              Ex-date
            </th>
            {showPaid && (
              <th scope="col" className="px-3 py-2 text-left font-medium">
                Paid
              </th>
            )}
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Amount
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Change
            </th>
          </tr>
        </thead>
        <tbody className="divide-y tabular-nums">
          {payments.map((payment) => (
            <tr key={payment.ex_date}>
              <td className="px-3 py-2">{payment.ex_date}</td>
              {showPaid && <td className="px-3 py-2">{payment.pay_date ?? <Unavailable />}</td>}
              <td className="px-3 py-2 text-right">
                <PerShare payment={payment} currency={currency} />
              </td>
              <td className="px-3 py-2 text-right">
                <Change value={payment.change} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
