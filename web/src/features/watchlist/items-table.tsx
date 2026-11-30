import { Link } from "@tanstack/react-router";
import { ArrowDown, ArrowUp, Bookmark, Trash2 } from "lucide-react";
import { useState } from "react";
import {
  useRemoveItem,
  useWatchlistItems,
  type Watchlist,
  type WatchlistItem,
} from "@/api/watchlist";
import { SymbolLabel } from "@/components/symbol-label";
import { Button } from "@/components/ui/button";
import { Change } from "@/components/ui/change";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorText } from "@/components/ui/error-text";
import { Unavailable } from "@/components/ui/unavailable";
import { Value } from "@/components/ui/value";
import { formatPercent, formatPrice } from "@/lib/format";
import { nextSort, type Sort, sortRows } from "@/lib/sort";

type SortKey = "symbol" | "name" | "price" | "change" | "yield";

const COLUMNS: { key: SortKey; label: string; className: string }[] = [
  { key: "symbol", label: "Symbol", className: "text-left" },
  { key: "name", label: "Name", className: "hidden text-left sm:table-cell" },
  { key: "price", label: "Price", className: "text-right" },
  { key: "change", label: "Day", className: "text-right" },
  { key: "yield", label: "TTM yield", className: "text-right" },
];

function sortValue(item: WatchlistItem, key: SortKey): string | number | null {
  switch (key) {
    case "symbol":
      return item.symbol_id;
    case "name":
      return item.display_name;
    case "price":
      return item.price === null ? null : Number(item.price);
    case "change":
      return item.change_pct === null ? null : Number(item.change_pct);
    case "yield":
      return item.ttm_yield === null ? null : Number(item.ttm_yield);
  }
}

export function ItemsTable({ watchlist }: { watchlist: Watchlist }) {
  const items = useWatchlistItems(watchlist.id);
  const remove = useRemoveItem(watchlist.id);
  const [sort, setSort] = useState<Sort<SortKey> | null>(null);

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
    <div className="overflow-x-auto rounded-xl border bg-card">
      <table className="w-full text-sm">
        <thead className="border-b text-xs text-muted-foreground">
          <tr>
            {COLUMNS.map((column) => {
              const active = sort?.key === column.key ? sort : null;
              return (
                <th
                  key={column.key}
                  scope="col"
                  aria-sort={active ? (active.desc ? "descending" : "ascending") : undefined}
                  className={`px-3 py-2 font-medium ${column.className}`}
                >
                  <button
                    type="button"
                    onClick={() => setSort(nextSort(sort, column.key))}
                    className="inline-flex items-center gap-1 hover:text-foreground"
                  >
                    {column.label}
                    {active &&
                      (active.desc ? (
                        <ArrowDown aria-hidden="true" className="size-3" />
                      ) : (
                        <ArrowUp aria-hidden="true" className="size-3" />
                      ))}
                  </button>
                </th>
              );
            })}
            <th scope="col" className="w-12">
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {items.data === undefined
            ? [0, 1, 2].map((row) => (
                <tr key={row}>
                  <td colSpan={COLUMNS.length + 1} className="px-3 py-3">
                    <div className="h-4 animate-pulse rounded bg-secondary" />
                  </td>
                </tr>
              ))
            : sortRows(items.data, sort, sortValue).map((item) => (
                <tr key={item.symbol_id}>
                  <td className="px-3 py-2">
                    <Link
                      to="/symbols/$symbolId"
                      params={{ symbolId: item.symbol_id }}
                      className="underline-offset-4 hover:underline"
                    >
                      <SymbolLabel symbol={item.symbol} currency={item.currency} />
                    </Link>
                  </td>
                  <td className="hidden max-w-64 truncate px-3 py-2 sm:table-cell">
                    {item.display_name ?? <Unavailable />}
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">
                    <Value value={item.price} format={formatPrice} />
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">
                    <Change value={item.change_pct} />
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">
                    <Value value={item.ttm_yield} format={formatPercent} />
                  </td>
                  <td className="px-2 py-1 text-right">
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Remove ${item.symbol} ${item.currency}`}
                      onClick={() => remove.mutate(item.symbol_id)}
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  </td>
                </tr>
              ))}
        </tbody>
      </table>
    </div>
  );
}
