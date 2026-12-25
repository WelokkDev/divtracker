import { DollarSign, Plus } from "lucide-react";
import { useState } from "react";
import { isFiltered, NO_FILTERS } from "@/api/activities";
import { useIncome } from "@/api/income";
import { accountOptions, usePortfolios } from "@/api/portfolios";
import { DateRange } from "@/components/date-range";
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
import { MultiSelect } from "@/components/ui/multi-select";
import { INCOME_COLUMNS, INCOME_PRESETS, incomeSortValue } from "@/features/income/income-columns";
import { IncomeSummaryTable } from "@/features/income/income-summary";
import { RecordIncomeDialog } from "@/features/income/record-income-dialog";
import { sortRows } from "@/lib/sort";

export function IncomePage() {
  const [filters, setFilters] = useState(NO_FILTERS);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [selected, setSelected] = useState<ReadonlySet<number>>(new Set());
  const [adding, setAdding] = useState(false);
  const table = useTableConfig("income", INCOME_COLUMNS, INCOME_PRESETS);
  const income = useIncome(filters);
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
      Record income
    </Button>
  );
  const data = income.data;
  const rows = data && sortRows(data.items, table.sort, incomeSortValue);
  const pageRows = rows?.slice((page - 1) * pageSize, page * pageSize);
  const selectedOnPage = (pageRows ?? []).map((row) => row.id).filter((id) => selected.has(id));
  const filtered = isFiltered(filters);
  const empty = data?.items.length === 0;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Income"
        description="Amounts stay in the currency they were paid in."
        action={!empty || filtered ? addButton : undefined}
      />
      {portfolios.data && !hasAccounts && (
        <NeedsAccount>Income is recorded in an account.</NeedsAccount>
      )}
      <ErrorText>{income.error?.message}</ErrorText>

      {empty && !filtered ? (
        <EmptyState
          icon={DollarSign}
          title="No income yet"
          description="Record dividends, distributions, return of capital, and interest as they arrive."
          action={addButton}
        />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <DateRange
              value={filters}
              onChange={(next) => {
                setFilters(next);
                restart();
              }}
            />
            <MultiSelect
              noun="accounts"
              options={accountOptions(portfolios.data ?? [])}
              selected={filters.accounts}
              onChange={(accounts) => {
                setFilters({ ...filters, accounts });
                restart();
              }}
            />
            <div className="ml-auto flex gap-2">
              <DeleteRows
                path="/income"
                noun={{ one: "income entry", many: "income entries" }}
                consequence="Holdings are worked out again without them."
                selected={selectedOnPage}
                onDeleted={restart}
              />
              <ColumnsMenu config={table} />
            </div>
          </div>
          {data && data.summary.subtotals.length > 0 && (
            <IncomeSummaryTable summary={data.summary} />
          )}
          <DataTable
            columns={table.visible}
            rows={pageRows}
            rowKey={(row) => row.id}
            sort={table.sort}
            onSort={(sort) => {
              table.setSort(sort);
              restart();
            }}
            selection={{ selected, onChange: setSelected }}
          />
          {rows && (
            <Pagination
              page={page}
              pageSize={pageSize}
              total={rows.length}
              noun="entries"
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
        <RecordIncomeDialog portfolios={portfolios.data} onSaved={close} onClose={close} />
      )}
    </div>
  );
}
