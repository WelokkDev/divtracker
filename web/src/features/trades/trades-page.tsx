import { Link } from "@tanstack/react-router";
import { ArrowLeftRight, Plus, Trash2, X } from "lucide-react";
import { useState } from "react";
import { accountOptions, usePortfolios } from "@/api/portfolios";
import { type Trade, type TradeFilters, useDeleteTrades, useTrades } from "@/api/trades";
import { PageHeader } from "@/components/layout/page-header";
import { ColumnsMenu } from "@/components/table/columns-menu";
import { DataTable } from "@/components/table/data-table";
import { Pagination } from "@/components/table/pagination";
import { useTableConfig } from "@/components/table/table-config";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorText } from "@/components/ui/error-text";
import { AddTradeDialog } from "@/features/trades/add-trade-dialog";
import { DeleteTradesDialog } from "@/features/trades/delete-trades-dialog";
import { TRADE_COLUMNS, TRADE_PRESETS } from "@/features/trades/trade-columns";
import { TradeFiltersBar } from "@/features/trades/trade-filters";
import { symbolText } from "@/lib/symbol";

type OpenDialog = "add" | "delete" | "delete-all" | null;

const NO_FILTERS: TradeFilters = { accounts: [], symbols: [] };

function isFiltered(filters: TradeFilters): boolean {
  const { from, to, side, accounts, symbols } = filters;
  return Boolean(from || to || side || accounts.length > 0 || symbols.length > 0);
}

function unknownPositionWarning(trade: Trade): string {
  return `${symbolText(trade)} in ${trade.account_name} no longer has a known quantity: a sale exceeds what was bought before it, or a split report conflicts with the recorded split.`;
}

export function TradesPage() {
  const [filters, setFilters] = useState(NO_FILTERS);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [selected, setSelected] = useState<ReadonlySet<number>>(new Set());
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const [warning, setWarning] = useState<string | null>(null);
  const table = useTableConfig("trades", TRADE_COLUMNS, TRADE_PRESETS);
  const trades = useTrades({ ...filters, page, pageSize, sort: table.sort });
  const portfolios = usePortfolios();
  const remove = useDeleteTrades();
  const hasAccounts = portfolios.data?.some((portfolio) => portfolio.accounts.length > 0);

  function restart() {
    setPage(1);
    setSelected(new Set());
  }

  function open(next: OpenDialog) {
    remove.reset();
    setDialog(next);
  }

  const close = () => setDialog(null);
  const addButton = (
    <Button onClick={() => open("add")} disabled={!hasAccounts}>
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
      {portfolios.data && !hasAccounts && (
        <p className="text-sm text-muted-foreground">
          Trades are held in accounts.{" "}
          <Link to="/settings" className="underline underline-offset-4">
            Create one in Settings
          </Link>{" "}
          first.
        </p>
      )}
      {warning && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-negative/40 p-3 text-sm"
        >
          <p className="flex-1">{warning}</p>
          <Button variant="ghost" size="icon" aria-label="Dismiss" onClick={() => setWarning(null)}>
            <X aria-hidden="true" />
          </Button>
        </div>
      )}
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
              <Button
                variant="secondary"
                disabled={selectedOnPage.length === 0}
                onClick={() => open("delete")}
              >
                <Trash2 aria-hidden="true" />
                Delete selected{selectedOnPage.length > 0 ? ` (${selectedOnPage.length})` : ""}
              </Button>
              <Button variant="ghost" onClick={() => open("delete-all")}>
                Delete all
              </Button>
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

      {dialog === "add" && portfolios.data && (
        <AddTradeDialog
          portfolios={portfolios.data}
          onSaved={(trade) => {
            setWarning(trade.position_quantity === null ? unknownPositionWarning(trade) : null);
            close();
          }}
          onClose={close}
        />
      )}
      {(dialog === "delete" || dialog === "delete-all") && (
        <DeleteTradesDialog
          count={dialog === "delete-all" ? "all" : selectedOnPage.length}
          pending={remove.isPending}
          error={remove.error}
          onConfirm={() =>
            remove.mutate(dialog === "delete-all" ? { all: true } : { ids: selectedOnPage }, {
              onSuccess: () => {
                close();
                restart();
              },
            })
          }
          onClose={close}
        />
      )}
    </div>
  );
}
