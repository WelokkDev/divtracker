import { CircleAlert } from "lucide-react";
import type { Trade } from "@/api/trades";
import { SymbolLink } from "@/components/symbol-link";
import type { Column, Preset } from "@/components/table/table-config";
import { Badge } from "@/components/ui/badge";
import { SignedMoney } from "@/components/ui/signed-money";
import { Unavailable } from "@/components/ui/unavailable";
import { Value } from "@/components/ui/value";
import { formatAccount, formatMoney, formatPerShare, formatQuantity } from "@/lib/format";

const UNKNOWN_REALIZED =
  "This sale's profit cannot be established: the position's quantity or cost is unknown.";

function RealizedPnl({ trade }: { trade: Trade }) {
  if (trade.side === "BUY") {
    return <Unavailable />;
  }
  if (trade.realized_pnl === null) {
    return <Badge icon={CircleAlert} label="Unknown" title={UNKNOWN_REALIZED} />;
  }
  return <SignedMoney value={trade.realized_pnl} />;
}

function SidePill({ side }: { side: Trade["side"] }) {
  const tone = side === "BUY" ? "bg-positive/10 text-positive" : "bg-negative/10 text-negative";
  return <span className={`rounded-md px-1.5 py-0.5 text-xs font-medium ${tone}`}>{side}</span>;
}

/** Every sortable column's id is the server's sort key. */
export const TRADE_COLUMNS: Column<Trade>[] = [
  { id: "trade_date", header: "Date", sortable: true, cell: (t) => t.trade_date },
  { id: "symbol", header: "Symbol", sortable: true, cell: (t) => <SymbolLink instrument={t} /> },
  {
    id: "name",
    header: "Name",
    wide: true,
    cell: (t) => (
      <span className="block max-w-48 truncate">{t.display_name ?? <Unavailable />}</span>
    ),
  },
  {
    id: "account",
    header: "Account",
    sortable: true,
    wide: true,
    cell: (t) => formatAccount(t.portfolio_name, t.account_name),
  },
  { id: "side", header: "Side", sortable: true, cell: (t) => <SidePill side={t.side} /> },
  {
    id: "quantity",
    header: "Quantity",
    align: "right",
    sortable: true,
    cell: (t) => formatQuantity(t.quantity),
  },
  {
    id: "price",
    header: "Price",
    align: "right",
    sortable: true,
    cell: (t) => <Value value={t.price} format={formatMoney} />,
  },
  {
    id: "commission",
    header: "Commission",
    align: "right",
    sortable: true,
    cell: (t) => <Value value={t.commission} format={formatMoney} />,
  },
  {
    id: "total_cost",
    header: "Cost",
    align: "right",
    sortable: true,
    cell: (t) => <Value value={t.total_cost} format={formatMoney} />,
  },
  {
    id: "net_proceeds",
    header: "Proceeds",
    align: "right",
    sortable: true,
    cell: (t) => <Value value={t.net_proceeds} format={formatMoney} />,
  },
  {
    id: "fx_rate_to_cad",
    header: "FX to CAD",
    align: "right",
    sortable: true,
    cell: (t) => <Value value={t.fx_rate_to_cad} format={formatPerShare} />,
  },
  {
    id: "realized_pnl",
    header: "Realized P&L",
    align: "right",
    cell: (t) => <RealizedPnl trade={t} />,
  },
];

export const TRADE_PRESETS: Preset[] = [
  { id: "default", label: "Default", hidden: ["name"] },
  { id: "compact", label: "Compact", hidden: ["name", "commission", "fx_rate_to_cad"] },
  { id: "detailed", label: "Detailed", hidden: [] },
];
