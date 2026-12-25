import { CircleAlert } from "lucide-react";
import type { Amount, Income } from "@/api/income";
import { SymbolLink } from "@/components/symbol-link";
import type { Column, Preset } from "@/components/table/table-config";
import { Badge } from "@/components/ui/badge";
import { CurrencyAmount } from "@/components/ui/currency-amount";
import { Unavailable } from "@/components/ui/unavailable";
import { Value } from "@/components/ui/value";
import { TYPE_LABELS } from "@/features/income/income-form";
import { formatAccount, formatPerShare, formatQuantity } from "@/lib/format";
import { numeric } from "@/lib/sort";

const DISAGREES =
  "The gross, withholding tax, and net entered do not add up, so none is worked out from the others.";

function AmountCell({ amount }: { amount: Amount | null }) {
  if (amount === null) {
    return <Unavailable />;
  }
  return (
    <span title={amount.derived ? "Worked out from the other amounts" : undefined}>
      <CurrencyAmount value={amount.value} currency={amount.currency} />
      {amount.derived && <span className="block text-xs text-muted-foreground">derived</span>}
    </span>
  );
}

const received = (income: Income) => income.net ?? income.amount;

const amountColumn = (
  id: string,
  header: string,
  pick: (income: Income) => Amount | null,
  wide = false,
): Column<Income> => ({
  id,
  header,
  align: "right",
  sortable: true,
  wide,
  cell: (income) => <AmountCell amount={pick(income)} />,
});

export const INCOME_COLUMNS: Column<Income>[] = [
  { id: "date", header: "Date", sortable: true, cell: (i) => i.date },
  {
    id: "type",
    header: "Type",
    sortable: true,
    cell: (i) => (
      <span className="flex items-center gap-2 whitespace-nowrap">
        {TYPE_LABELS[i.event_type]}
        {i.consistent === false && (
          <Badge icon={CircleAlert} label="Does not reconcile" title={DISAGREES} />
        )}
      </span>
    ),
  },
  {
    id: "symbol",
    header: "Security",
    sortable: true,
    cell: (i) => (i.security ? <SymbolLink instrument={i.security} /> : <Unavailable />),
  },
  {
    id: "account",
    header: "Account",
    sortable: true,
    wide: true,
    cell: (i) => formatAccount(i.portfolio_name, i.account_name),
  },
  amountColumn("gross", "Gross", (i) => i.gross),
  amountColumn("withholding", "Withholding", (i) => i.withholding, true),
  amountColumn("received", "Net / amount", received),
  {
    id: "quantity",
    header: "Shares",
    align: "right",
    sortable: true,
    cell: (i) => <Value value={i.quantity} format={formatQuantity} />,
  },
  amountColumn("reported_value", "Share value", (i) => i.reported_value, true),
  amountColumn("cash_in_lieu", "Cash in lieu", (i) => i.cash_in_lieu, true),
  {
    id: "per_share_rate",
    header: "Per share",
    align: "right",
    sortable: true,
    wide: true,
    cell: (i) => <Value value={i.per_share_rate} format={formatPerShare} />,
  },
  {
    id: "ex_date",
    header: "Ex-date",
    sortable: true,
    wide: true,
    cell: (i) => i.ex_date ?? <Unavailable />,
  },
  {
    id: "pay_date",
    header: "Pay date",
    sortable: true,
    wide: true,
    cell: (i) => i.pay_date ?? <Unavailable />,
  },
  {
    id: "fx_rate_to_cad",
    header: "FX to CAD",
    align: "right",
    sortable: true,
    wide: true,
    cell: (i) => <Value value={i.fx_rate_to_cad} format={formatPerShare} />,
  },
];

export const INCOME_PRESETS: Preset[] = [
  {
    id: "default",
    label: "Default",
    hidden: ["reported_value", "cash_in_lieu", "ex_date", "fx_rate_to_cad"],
  },
  {
    id: "compact",
    label: "Compact",
    hidden: [
      "withholding",
      "reported_value",
      "cash_in_lieu",
      "per_share_rate",
      "ex_date",
      "pay_date",
      "fx_rate_to_cad",
    ],
  },
  { id: "detailed", label: "Detailed", hidden: [] },
];

const amountValue = (amount: Amount | null) => numeric(amount?.value ?? null);

export function incomeSortValue(i: Income, key: string): string | number | null {
  switch (key) {
    case "date":
    case "ex_date":
    case "pay_date":
      return i[key];
    case "type":
      return TYPE_LABELS[i.event_type];
    case "symbol":
      return i.security?.symbol ?? null;
    case "account":
      return formatAccount(i.portfolio_name, i.account_name);
    case "gross":
    case "withholding":
    case "reported_value":
    case "cash_in_lieu":
      return amountValue(i[key]);
    case "received":
      return amountValue(received(i));
    case "quantity":
    case "per_share_rate":
    case "fx_rate_to_cad":
      return numeric(i[key]);
    default:
      return null;
  }
}
