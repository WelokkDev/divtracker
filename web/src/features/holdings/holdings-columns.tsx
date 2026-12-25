import { CircleAlert } from "lucide-react";
import type { Holding } from "@/api/holdings";
import { SymbolLink } from "@/components/symbol-link";
import type { Column, Preset } from "@/components/table/table-config";
import { Badge } from "@/components/ui/badge";
import { Change } from "@/components/ui/change";
import { SignedMoney } from "@/components/ui/signed-money";
import { Unavailable } from "@/components/ui/unavailable";
import { Value } from "@/components/ui/value";
import { formatAccount, formatMoney, formatQuantity } from "@/lib/format";
import { numeric } from "@/lib/sort";
import { unknownReason } from "@/lib/unknown";

export const isClosed = (holding: Holding) =>
  holding.quantity !== null && Number(holding.quantity) === 0;

function UnknownBadge({ holding, label }: { holding: Holding; label: string }) {
  return holding.unknown === null ? (
    <Unavailable />
  ) : (
    <Badge
      icon={CircleAlert}
      label={label}
      title={unknownReason(holding.unknown, holding.currency)}
    />
  );
}

function ProfitOrLoss({ holding }: { holding: Holding }) {
  if (isClosed(holding)) {
    return holding.realized_pnl_cad === null ? (
      <UnknownBadge holding={holding} label="Incomplete" />
    ) : (
      <>
        <SignedMoney value={holding.realized_pnl_cad} />
        <span className="block text-xs text-muted-foreground">realized</span>
      </>
    );
  }
  if (holding.quantity !== null && holding.cost_basis === null) {
    return <UnknownBadge holding={holding} label="Basis unknown" />;
  }
  return (
    <>
      <SignedMoney value={holding.unrealized_pnl_cad} />
      {holding.unrealized_pnl_pct !== null && (
        <span className="block text-xs">
          <Change value={holding.unrealized_pnl_pct} />
        </span>
      )}
    </>
  );
}

export const HOLDING_COLUMNS: Column<Holding>[] = [
  { id: "symbol", header: "Symbol", sortable: true, cell: (h) => <SymbolLink instrument={h} /> },
  {
    id: "account",
    header: "Account",
    sortable: true,
    wide: true,
    cell: (h) => formatAccount(h.portfolio_name, h.account_name),
  },
  {
    id: "quantity",
    header: "Quantity",
    align: "right",
    sortable: true,
    cell: (h) =>
      h.quantity === null ? (
        <UnknownBadge holding={h} label="Needs attention" />
      ) : (
        formatQuantity(h.quantity)
      ),
  },
  {
    id: "avg_cost",
    header: "Avg cost",
    align: "right",
    sortable: true,
    cell: (h) => <Value value={h.avg_cost} format={formatMoney} />,
  },
  {
    id: "cost_basis",
    header: "Cost",
    align: "right",
    sortable: true,
    cell: (h) => <Value value={h.cost_basis} format={formatMoney} />,
  },
  {
    id: "price",
    header: "Price",
    align: "right",
    sortable: true,
    cell: (h) => <Value value={h.price} format={formatMoney} />,
  },
  {
    id: "change",
    header: "Day",
    align: "right",
    sortable: true,
    cell: (h) => <Change value={h.change_pct} />,
  },
  {
    id: "cost_basis_cad",
    header: "Cost (CAD)",
    align: "right",
    sortable: true,
    cell: (h) => <Value value={h.cost_basis_cad} format={formatMoney} />,
  },
  {
    id: "market_value_cad",
    header: "Value (CAD)",
    align: "right",
    sortable: true,
    cell: (h) => <Value value={h.market_value_cad} format={formatMoney} />,
  },
  {
    id: "pnl",
    header: "P&L (CAD)",
    align: "right",
    sortable: true,
    cell: (h) => <ProfitOrLoss holding={h} />,
  },
];

export const HOLDING_PRESETS: Preset[] = [
  { id: "default", label: "Default", hidden: ["cost_basis", "cost_basis_cad"] },
  {
    id: "compact",
    label: "Compact",
    hidden: ["cost_basis", "cost_basis_cad", "avg_cost", "change"],
  },
  { id: "detailed", label: "Detailed", hidden: [] },
];

export function holdingSortValue(h: Holding, key: string): string | number | null {
  switch (key) {
    case "symbol":
      return h.symbol_id;
    case "account":
      return formatAccount(h.portfolio_name, h.account_name);
    case "change":
      return numeric(h.change_pct);
    case "pnl":
      return numeric(isClosed(h) ? h.realized_pnl_cad : h.unrealized_pnl_cad);
    case "quantity":
    case "avg_cost":
    case "cost_basis":
    case "price":
    case "cost_basis_cad":
    case "market_value_cad":
      return numeric(h[key]);
    default:
      return null;
  }
}
