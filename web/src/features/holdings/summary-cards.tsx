import type { ReactNode } from "react";
import type { HoldingsSummary } from "@/api/holdings";
import { Change } from "@/components/ui/change";
import { SignedMoney } from "@/components/ui/signed-money";
import { Value } from "@/components/ui/value";
import { formatMoney } from "@/lib/format";

function StatCard({ label, value, note }: { label: string; value: ReactNode; note?: string }) {
  return (
    <div className="rounded-xl border bg-card p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 text-lg font-semibold tabular-nums">{value}</p>
      {note && <p className="mt-1 text-xs text-muted-foreground">{note}</p>}
    </div>
  );
}

const plural = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`;

export function SummaryCards({ summary }: { summary: HoldingsSummary }) {
  const leftOut = (count: number, why: string) =>
    count > 0 ? `Leaves out ${plural(count, "position")} ${why}` : undefined;
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <StatCard
        label="Market value (CAD)"
        value={<Value value={summary.total_market_value_cad} format={formatMoney} />}
        note={leftOut(summary.no_quote, "without a price or FX rate")}
      />
      <StatCard
        label="Cost basis (CAD)"
        value={<Value value={summary.total_cost_basis_cad} format={formatMoney} />}
        note={leftOut(
          summary.open_positions - summary.cost_basis_positions,
          "without a known cost or FX rate",
        )}
      />
      <StatCard
        label="Unrealized P&L (CAD)"
        value={
          <>
            <SignedMoney value={summary.total_unrealized_pnl_cad} />{" "}
            {summary.total_unrealized_pnl_cad !== null && (
              <span className="text-sm">
                <Change value={summary.total_unrealized_pnl_pct} />
              </span>
            )}
          </>
        }
        note={leftOut(
          summary.open_positions - summary.unrealized_positions,
          "without a value or a cost",
        )}
      />
      <StatCard
        label="Open positions"
        value={summary.open_positions}
        note={
          summary.unknown_quantity > 0
            ? `${summary.unknown_quantity} more ${summary.unknown_quantity === 1 ? "needs" : "need"} attention`
            : `Across ${plural(summary.accounts, "account")}`
        }
      />
    </div>
  );
}
