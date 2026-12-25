import { ArrowDownUp, Plus } from "lucide-react";
import { useState } from "react";
import { isFiltered, NO_FILTERS } from "@/api/activities";
import { accountOptions, usePortfolios } from "@/api/portfolios";
import { useTransfers } from "@/api/transfers";
import { DateRange } from "@/components/date-range";
import { PageHeader } from "@/components/layout/page-header";
import { NeedsAccount } from "@/components/needs-account";
import { ColumnsMenu } from "@/components/table/columns-menu";
import { DataTable } from "@/components/table/data-table";
import { DeleteRows } from "@/components/table/delete-rows";
import { useTableConfig } from "@/components/table/table-config";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorText } from "@/components/ui/error-text";
import { MultiSelect } from "@/components/ui/multi-select";
import { Warning } from "@/components/ui/warning";
import { RecordTransferDialog } from "@/features/transfers/record-transfer-dialog";
import {
  TRANSFER_COLUMNS,
  TRANSFER_PRESETS,
  transferSortValue,
} from "@/features/transfers/transfer-columns";
import { sortRows } from "@/lib/sort";
import { positionWarning } from "@/lib/unknown";

export function TransfersPage() {
  const [filters, setFilters] = useState(NO_FILTERS);
  const [selected, setSelected] = useState<ReadonlySet<number>>(new Set());
  const [adding, setAdding] = useState(false);
  const [warning, setWarning] = useState<string | null>(null);
  const table = useTableConfig("transfers", TRANSFER_COLUMNS, TRANSFER_PRESETS);
  const transfers = useTransfers(filters);
  const portfolios = usePortfolios();
  const hasAccounts = portfolios.data?.some((portfolio) => portfolio.accounts.length > 0);

  const close = () => setAdding(false);
  const addButton = (
    <Button onClick={() => setAdding(true)} disabled={!hasAccounts}>
      <Plus aria-hidden="true" />
      Record transfer
    </Button>
  );
  const rows = transfers.data && sortRows(transfers.data, table.sort, transferSortValue);
  const selectedRows = (rows ?? []).map((row) => row.id).filter((id) => selected.has(id));
  const filtered = isFiltered(filters);
  const empty = transfers.data?.length === 0;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Securities Transfers"
        description="Shares moved into or out of an account without a purchase or a sale."
        action={!empty || filtered ? addButton : undefined}
      />
      {portfolios.data && !hasAccounts && (
        <NeedsAccount>Transfers are recorded in an account.</NeedsAccount>
      )}
      {warning && <Warning onDismiss={() => setWarning(null)}>{warning}</Warning>}
      <ErrorText>{transfers.error?.message}</ErrorText>

      {empty && !filtered ? (
        <EmptyState
          icon={ArrowDownUp}
          title="No transfers yet"
          description="Record shares that arrive from, or leave for, another account or broker."
          action={addButton}
        />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <DateRange
              value={filters}
              onChange={(next) => {
                setFilters(next);
                setSelected(new Set());
              }}
            />
            <MultiSelect
              noun="accounts"
              options={accountOptions(portfolios.data ?? [])}
              selected={filters.accounts}
              onChange={(accounts) => {
                setFilters({ ...filters, accounts });
                setSelected(new Set());
              }}
            />
            <div className="ml-auto flex gap-2">
              <DeleteRows
                path="/transfers"
                noun={{ one: "transfer", many: "transfers" }}
                consequence="Holdings are worked out again without them."
                selected={selectedRows}
                onDeleted={() => setSelected(new Set())}
              />
              <ColumnsMenu config={table} />
            </div>
          </div>
          <DataTable
            columns={table.visible}
            rows={rows}
            rowKey={(row) => row.id}
            sort={table.sort}
            onSort={table.setSort}
            selection={{ selected, onChange: setSelected }}
          />
        </>
      )}

      {adding && portfolios.data && (
        <RecordTransferDialog
          portfolios={portfolios.data}
          onSaved={(transfer) => {
            setWarning(positionWarning(transfer));
            close();
          }}
          onClose={close}
        />
      )}
    </div>
  );
}
