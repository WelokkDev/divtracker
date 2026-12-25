import { ArrowLeftRight, Plus } from "lucide-react";
import { useState } from "react";
import { isFiltered as hasActivityFilters } from "@/api/activities";
import { accountOptions, usePortfolios } from "@/api/portfolios";
import { type TradeFilters, useTrades } from "@/api/trades";
import { PageHeader } from "@/components/layout/page-header";
import { NeedsAccount } from "@/components/needs-account";
import { ColumnsMenu } from "@/components/table/columns-menu";
import { DataTable } from "@/components/table/data-table";
import { DeleteRows } from "@/components/table/delete-rows";
import { Pagination } from "@/components/table/pagination";
import { useTableConfig } from "@/components/table/table-config";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorText } from "@/components/ui/error-text";
import { Warning } from "@/components/ui/warning";
import { AddTradeDialog } from "@/features/trades/add-trade-dialog";
import { TRADE_COLUMNS, TRADE_PRESETS } from "@/features/trades/trade-columns";
import { TradeFiltersBar } from "@/features/trades/trade-filters";
import { positionWarning } from "@/lib/unknown";

const NO_FILTERS: TradeFilters = { accounts: [], symbols: [] };

function isFiltered(filters: TradeFilters): boolean {
  return hasActivityFilters(filters) || Boolean(filters.side || filters.symbols.length > 0);
}

export function TradesPage() {
  const [filters, setFilters] = useState(NO_FILTERS);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [selected, setSelected] = useState<ReadonlySet<number>>(new Set());
  const [adding, setAdding] = useState(false);
  const [warning, setWarning] = useState<string | null>(null);
  const table = useTableConfig("trades", TRADE_COLUMNS, TRADE_PRESETS);
  const trades = useTrades({ ...filters, page, pageSize, sort: table.sort });
  const portfolios = usePortfolios();
  const hasAccounts = portfolios.data?.some((portfolio) => portfolio.accounts.length > 0);

  function restart() {
    setPage(1);
    setSelected(new Set());
  }

  const close = () => setAdding(false);
  const addButton = (
    <Button onClick={() => setAdding(true)} disabled={!hasAccounts}>
      <Plus aria-hidden="true" />
      Add trade
    </Button>
  );
  const data = trades.data;
  const selectedOnPage = (data?.trades ?? [])
    .map((trade) => trade.id)
    .filter((id) => selected.has(id));
  const filtered = isFiltered(filters);

  return (
    <div className="space-y-4">
      <PageHeader title="Trades" action={data?.total !== 0 || filtered ? addButton : undefined} />
      {portfolios.data && !hasAccounts && <NeedsAccount>Trades are held in accounts.</NeedsAccount>}
      {warning && <Warning onDismiss={() => setWarning(null)}>{warning}</Warning>}
      <ErrorText>{trades.error?.message}</ErrorText>

      {data?.total === 0 && !filtered ? (
        <EmptyState
          icon={ArrowLeftRight}
          title="No trades yet"
          description="Each trade you enter updates your holdings."
          action={addButton}
        />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <TradeFiltersBar
              filters={filters}
              accounts={accountOptions(portfolios.data ?? [])}
              onChange={(next) => {
                setFilters(next);
                restart();
              }}
            />
            <div className="ml-auto flex gap-2">
              <DeleteRows
                path="/trades"
                noun={{ one: "trade", many: "trades" }}
                consequence="Holdings and realized P&L are worked out again without them."
                selected={selectedOnPage}
                onDeleted={restart}
              />
              <ColumnsMenu config={table} />
            </div>
          </div>
          <DataTable
            columns={table.visible}
            rows={data?.trades}
            rowKey={(trade) => trade.id}
            sort={table.sort}
            onSort={(sort) => {
              table.setSort(sort);
              restart();
            }}
            selection={{ selected, onChange: setSelected }}
          />
          {data && (
            <Pagination
              page={page}
              pageSize={pageSize}
              total={data.total}
              noun="trades"
              onPage={(next) => {
                setPage(next);
                setSelected(new Set());
              }}
              onPageSize={(size) => {
                setPageSize(size);
                restart();
              }}
            />
          )}
        </>
      )}

      {adding && portfolios.data && (
        <AddTradeDialog
          portfolios={portfolios.data}
          onSaved={(trade) => {
            setWarning(positionWarning(trade));
            close();
          }}
          onClose={close}
        />
      )}
    </div>
  );
}
