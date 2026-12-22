import { Link } from "@tanstack/react-router";
import { Briefcase } from "lucide-react";
import { useState } from "react";
import { type HoldingsQuery, useHoldings } from "@/api/holdings";
import { accountOptions, usePortfolios } from "@/api/portfolios";
import { PageHeader } from "@/components/layout/page-header";
import { ColumnsMenu } from "@/components/table/columns-menu";
import { DataTable } from "@/components/table/data-table";
import { useTableConfig } from "@/components/table/table-config";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorText } from "@/components/ui/error-text";
import { MultiSelect } from "@/components/ui/multi-select";
import { SegmentedFilter } from "@/components/ui/segmented";
import {
  HOLDING_COLUMNS,
  HOLDING_PRESETS,
  holdingSortValue,
  isClosed,
} from "@/features/holdings/holdings-columns";
import { SummaryCards } from "@/features/holdings/summary-cards";
import { formatPerShare } from "@/lib/format";
import { sortRows } from "@/lib/sort";

const CURRENCIES = ["CAD", "USD"] as const;

/** `2026-03-10T15:30:00Z` as `2026-03-10 15:30 UTC`. */
const asOf = (timestamp: string) => `${timestamp.slice(0, 10)} ${timestamp.slice(11, 16)} UTC`;

export function HoldingsPage() {
  const [query, setQuery] = useState<HoldingsQuery>({ accounts: [], includeClosed: false });
  const holdings = useHoldings(query);
  const portfolios = usePortfolios();
  const table = useTableConfig("holdings", HOLDING_COLUMNS, HOLDING_PRESETS);
  const data = holdings.data;
  const filtered = query.accounts.length > 0 || query.currency !== undefined;

  const summary = data?.summary;
  return (
    <div className="space-y-4">
      <PageHeader
        title="Holdings"
        description={
          summary &&
          [
            summary.quotes_as_of ? `Prices as of ${asOf(summary.quotes_as_of)}` : "No prices yet",
            summary.fx_usd_cad && `USD/CAD ${formatPerShare(summary.fx_usd_cad)}`,
          ]
            .filter(Boolean)
            .join(" · ")
        }
      />
      {summary && data.holdings.length > 0 && <SummaryCards summary={summary} />}

      <div className="flex flex-wrap items-center gap-2">
        <MultiSelect
          noun="accounts"
          options={accountOptions(portfolios.data ?? [])}
          selected={query.accounts}
          onChange={(accounts) => setQuery({ ...query, accounts })}
        />
        <SegmentedFilter
          label="Currency"
          options={CURRENCIES}
          value={query.currency}
          onChange={(currency) => setQuery({ ...query, currency })}
        />
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={query.includeClosed}
            onChange={(event) => setQuery({ ...query, includeClosed: event.target.checked })}
          />
          Show closed
        </label>
        <div className="ml-auto">
          <ColumnsMenu config={table} />
        </div>
      </div>

      <ErrorText>{holdings.error?.message}</ErrorText>
      {data?.holdings.length === 0 ? (
        filtered || query.includeClosed ? (
          <p className="text-sm text-muted-foreground">Nothing matches these filters.</p>
        ) : (
          <EmptyState
            icon={Briefcase}
            title="No open positions"
            description={<Link to="/trades">Add a trade to get started</Link>}
          />
        )
      ) : (
        <DataTable
          columns={table.visible}
          rows={data && sortRows(data.holdings, table.sort, holdingSortValue)}
          rowKey={(holding) => `${holding.account_id} ${holding.symbol_id}`}
          sort={table.sort}
          onSort={table.setSort}
          rowClassName={(holding) => (isClosed(holding) ? "text-muted-foreground" : "")}
        />
      )}
    </div>
  );
}
