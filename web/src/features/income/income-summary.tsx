import { CircleAlert } from "lucide-react";
import type { Category, IncomeSummary, Subtotal } from "@/api/income";
import { DataTable } from "@/components/table/data-table";
import type { Column } from "@/components/table/table-config";
import { Badge } from "@/components/ui/badge";
import { formatMoney, formatQuantity } from "@/lib/format";

const CATEGORIES: Record<Category, string> = {
  cash_distribution: "Dividends and distributions",
  return_of_capital: "Return of capital",
  stock_dividend: "Stock dividends",
  interest: "Interest",
  other_income: "Other income",
};

const METRICS: Record<string, string> = {
  gross: "Gross",
  net: "Net",
  withholding: "Withholding tax",
  amount: "Amount",
  quantity: "Shares",
  reported_value: "Share value",
  cash_in_lieu: "Cash in lieu",
};

const metric = (name: string) => METRICS[name] ?? name;

/** A currency, or `MAPL_USD` as `MAPL USD` for shares. */
const scope = (s: Subtotal) => s.scope.replace(/_(?=[^_]*$)/, " ");

function Total({ subtotal }: { subtotal: Subtotal }) {
  const format = subtotal.metric === "quantity" ? formatQuantity : formatMoney;
  if (subtotal.total !== null) {
    return format(subtotal.total);
  }
  const missing = subtotal.unknown_count + subtotal.unscoped_unknown_count;
  const title = `The total is unknown. Entries without this amount: ${missing}.`;
  return (
    <>
      <Badge icon={CircleAlert} label="Incomplete" title={title} />
      <span className="block text-xs text-muted-foreground">
        {format(subtotal.known_sum)} known
      </span>
    </>
  );
}

const COLUMNS: Column<Subtotal>[] = [
  { id: "category", header: "Income", cell: (s) => CATEGORIES[s.category] },
  { id: "metric", header: "Measure", cell: (s) => metric(s.metric) },
  { id: "scope", header: "In", cell: scope },
  { id: "total", header: "Total", align: "right", cell: (s) => <Total subtotal={s} /> },
  { id: "events", header: "Entries", align: "right", wide: true, cell: (s) => s.event_count },
];

/** The metrics with a missing value that no subtotal counts, so no row shows as incomplete. */
function uncounted({ coverage, subtotals }: IncomeSummary) {
  return coverage.filter((c) => {
    const counted = subtotals
      .filter((s) => s.category === c.category && s.metric === c.metric)
      .reduce((sum, s) => sum + s.unscoped_unknown_count, 0);
    return c.unscoped_unknown_count > counted;
  });
}

/** Totals per currency. Nothing is converted or added across currencies. */
export function IncomeSummaryTable({ summary }: { summary: IncomeSummary }) {
  return (
    <div className="space-y-2">
      <DataTable
        columns={COLUMNS}
        rows={summary.subtotals}
        rowKey={(s) => `${s.category} ${s.metric} ${s.scope}`}
      />
      {uncounted(summary).map((c) => (
        <p key={`${c.category} ${c.metric}`} className="text-xs text-muted-foreground">
          {metric(c.metric)} is not recorded on{" "}
          {c.unscoped_unknown_count === c.event_count ? "any" : c.unscoped_unknown_count} of the{" "}
          {c.event_count} {CATEGORIES[c.category].toLowerCase()} entries.
        </p>
      ))}
      {summary.inconsistent_count > 0 && (
        <p className="text-xs text-muted-foreground">
          {summary.inconsistent_count} of the entries do not reconcile: their gross, withholding
          tax, and net disagree.
        </p>
      )}
    </div>
  );
}
