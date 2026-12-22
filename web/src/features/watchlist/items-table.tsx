import { Bookmark, Trash2 } from "lucide-react";
import { useState } from "react";
import {
  useRemoveItem,
  useWatchlistItems,
  type Watchlist,
  type WatchlistItem,
} from "@/api/watchlist";
import { SymbolLink } from "@/components/symbol-link";
import { DataTable } from "@/components/table/data-table";
import type { Column } from "@/components/table/table-config";
import { Button } from "@/components/ui/button";
import { Change } from "@/components/ui/change";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorText } from "@/components/ui/error-text";
import { Unavailable } from "@/components/ui/unavailable";
import { Value } from "@/components/ui/value";
import { formatMoney, formatPercent } from "@/lib/format";
import { numeric, type Sort, sortRows } from "@/lib/sort";
import { symbolText } from "@/lib/symbol";

const COLUMNS: Column<WatchlistItem>[] = [
  {
    id: "symbol",
    header: "Symbol",
    sortable: true,
    cell: (item) => <SymbolLink instrument={item} />,
  },
  {
    id: "name",
    header: "Name",
    sortable: true,
    wide: true,
    cell: (item) => (
      <span className="block max-w-64 truncate">{item.display_name ?? <Unavailable />}</span>
    ),
  },
  {
    id: "price",
    header: "Price",
    align: "right",
    sortable: true,
    cell: (item) => <Value value={item.price} format={formatMoney} />,
  },
  {
    id: "change",
    header: "Day",
    align: "right",
    sortable: true,
    cell: (item) => <Change value={item.change_pct} />,
  },
  {
    id: "yield",
    header: "TTM yield",
    align: "right",
    sortable: true,
    cell: (item) => <Value value={item.ttm_yield} format={formatPercent} />,
  },
];

function sortValue(item: WatchlistItem, key: string): string | number | null {
  switch (key) {
    case "symbol":
      return item.symbol_id;
    case "name":
      return item.display_name;
    case "price":
      return numeric(item.price);
    case "change":
      return numeric(item.change_pct);
    default:
      return numeric(item.ttm_yield);
  }
}

export function ItemsTable({ watchlist }: { watchlist: Watchlist }) {
  const items = useWatchlistItems(watchlist.id);
  const remove = useRemoveItem(watchlist.id);
  const [sort, setSort] = useState<Sort[]>([]);

  if (items.isError) {
    return <ErrorText>{items.error.message}</ErrorText>;
  }
  if (items.data?.length === 0) {
    return (
      <EmptyState
        icon={Bookmark}
        title={`“${watchlist.name}” is empty`}
        description="Look up a ticker above to add it."
      />
    );
  }
  return (
    <DataTable
      columns={COLUMNS}
      rows={items.data && sortRows(items.data, sort, sortValue)}
      rowKey={(item) => item.symbol_id}
      sort={sort}
      onSort={setSort}
      actions={(item) => (
        <Button
          variant="ghost"
          size="icon"
          aria-label={`Remove ${symbolText(item)}`}
          onClick={() => remove.mutate(item.symbol_id)}
        >
          <Trash2 aria-hidden="true" />
        </Button>
      )}
    />
  );
}
