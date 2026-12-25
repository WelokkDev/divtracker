import type { Transfer } from "@/api/transfers";
import { SymbolLink } from "@/components/symbol-link";
import type { Column, Preset } from "@/components/table/table-config";
import { CurrencyAmount } from "@/components/ui/currency-amount";
import { Unavailable } from "@/components/ui/unavailable";
import { formatAccount, formatQuantity } from "@/lib/format";
import { numeric } from "@/lib/sort";

export const DIRECTION_LABELS: Record<Transfer["direction"], string> = {
  TRANSFER_IN: "In",
  TRANSFER_OUT: "Out",
};

function DirectionPill({ direction }: { direction: Transfer["direction"] }) {
  const tone =
    direction === "TRANSFER_IN" ? "bg-positive/10 text-positive" : "bg-negative/10 text-negative";
  return (
    <span className={`rounded-md px-1.5 py-0.5 text-xs font-medium ${tone}`}>
      {DIRECTION_LABELS[direction]}
    </span>
  );
}

export const TRANSFER_COLUMNS: Column<Transfer>[] = [
  { id: "date", header: "Date", sortable: true, cell: (t) => t.date },
  {
    id: "direction",
    header: "Direction",
    sortable: true,
    cell: (t) => <DirectionPill direction={t.direction} />,
  },
  { id: "symbol", header: "Symbol", sortable: true, cell: (t) => <SymbolLink instrument={t} /> },
  {
    id: "account",
    header: "Account",
    sortable: true,
    wide: true,
    cell: (t) => formatAccount(t.portfolio_name, t.account_name),
  },
  {
    id: "quantity",
    header: "Quantity",
    align: "right",
    sortable: true,
    cell: (t) => formatQuantity(t.quantity),
  },
  {
    id: "basis",
    header: "Basis",
    align: "right",
    sortable: true,
    cell: (t) => <CurrencyAmount value={t.basis} currency={t.basis_currency} />,
  },
  {
    id: "acquired",
    header: "Acquired",
    sortable: true,
    wide: true,
    cell: (t) => t.acquired ?? <Unavailable />,
  },
  {
    id: "reference",
    header: "Reference",
    wide: true,
    cell: (t) => <span className="block max-w-48 truncate">{t.reference ?? <Unavailable />}</span>,
  },
  {
    id: "market_value",
    header: "Market value",
    align: "right",
    sortable: true,
    wide: true,
    cell: (t) => <CurrencyAmount value={t.market_value} currency={t.market_value_currency} />,
  },
];

export const TRANSFER_PRESETS: Preset[] = [
  { id: "default", label: "Default", hidden: ["market_value"] },
  { id: "compact", label: "Compact", hidden: ["acquired", "reference", "market_value"] },
  { id: "detailed", label: "Detailed", hidden: [] },
];

export function transferSortValue(t: Transfer, key: string): string | number | null {
  switch (key) {
    case "date":
    case "direction":
    case "symbol":
    case "acquired":
      return t[key];
    case "account":
      return formatAccount(t.portfolio_name, t.account_name);
    case "quantity":
    case "basis":
    case "market_value":
      return numeric(t[key]);
    default:
      return null;
  }
}
