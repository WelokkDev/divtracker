import { ArrowDown, ArrowUp } from "lucide-react";
import type { ReactNode } from "react";
import type { Column } from "@/components/table/table-config";
import { nextSorts, type Sort } from "@/lib/sort";

type Selection<K> = {
  selected: ReadonlySet<K>;
  onChange: (next: Set<K>) => void;
};

type DataTableProps<T, K> = {
  columns: readonly Column<T>[];
  /** `undefined` while loading. The caller shows its own empty state when nothing is filtered. */
  rows: readonly T[] | undefined;
  rowKey: (row: T) => K;
  sort?: readonly Sort[];
  onSort?: (sort: Sort[]) => void;
  selection?: Selection<K>;
  rowClassName?: (row: T) => string;
  actions?: (row: T) => ReactNode;
};

function cellClass(column: { align?: "right"; wide?: boolean }): string {
  return `px-3 py-2 whitespace-nowrap ${column.align === "right" ? "text-right tabular-nums" : "text-left"} ${column.wide ? "hidden sm:table-cell" : ""}`;
}

/** The caller sorts the rows. */
export function DataTable<T, K extends string | number>({
  columns,
  rows,
  rowKey,
  sort = [],
  onSort,
  selection,
  rowClassName,
  actions,
}: DataTableProps<T, K>) {
  const span = columns.length + (selection ? 1 : 0) + (actions ? 1 : 0);
  const keys = rows?.map(rowKey) ?? [];
  const allSelected = keys.length > 0 && keys.every((key) => selection?.selected.has(key));

  function toggle(key: K) {
    if (!selection) {
      return;
    }
    const next = new Set(selection.selected);
    if (!next.delete(key)) {
      next.add(key);
    }
    selection.onChange(next);
  }

  return (
    <div className="relative overflow-x-auto rounded-xl border bg-card">
      <table className="w-full text-sm">
        <thead className="border-b text-xs text-muted-foreground">
          <tr>
            {selection && (
              <th scope="col" className="w-8 px-3 py-2">
                <input
                  type="checkbox"
                  aria-label="Select every row on this page"
                  checked={allSelected}
                  onChange={() => selection.onChange(allSelected ? new Set() : new Set(keys))}
                />
              </th>
            )}
            {columns.map((column) => {
              const index = sort.findIndex((item) => item.key === column.id);
              const active = sort[index];
              return (
                <th
                  key={column.id}
                  scope="col"
                  aria-sort={active ? (active.desc ? "descending" : "ascending") : undefined}
                  className={`${cellClass(column)} font-medium`}
                >
                  {column.sortable && onSort ? (
                    <button
                      type="button"
                      title="Click to sort, shift-click to add"
                      onClick={(event) => onSort(nextSorts(sort, column.id, event.shiftKey))}
                      className="inline-flex items-center gap-1 hover:text-foreground"
                    >
                      {column.header}
                      {active &&
                        (active.desc ? (
                          <ArrowDown aria-hidden="true" className="size-3" />
                        ) : (
                          <ArrowUp aria-hidden="true" className="size-3" />
                        ))}
                      {active && sort.length > 1 && <span>{index + 1}</span>}
                    </button>
                  ) : (
                    column.header
                  )}
                </th>
              );
            })}
            {actions && (
              <th scope="col" className="w-12">
                <span className="sr-only">Actions</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody className="divide-y">
          {rows?.length === 0 && (
            <tr>
              <td colSpan={span} className="px-3 py-6 text-center text-muted-foreground">
                Nothing matches these filters.
              </td>
            </tr>
          )}
          {rows === undefined
            ? [0, 1, 2].map((row) => (
                <tr key={row}>
                  <td colSpan={span} className="px-3 py-3">
                    <div className="h-4 animate-pulse rounded bg-secondary" />
                  </td>
                </tr>
              ))
            : rows.map((row) => {
                const key = rowKey(row);
                return (
                  <tr key={key} className={rowClassName?.(row)}>
                    {selection && (
                      <td className="px-3 py-2">
                        <input
                          type="checkbox"
                          aria-label="Select this row"
                          checked={selection.selected.has(key)}
                          onChange={() => toggle(key)}
                        />
                      </td>
                    )}
                    {columns.map((column) => (
                      <td key={column.id} className={cellClass(column)}>
                        {column.cell(row)}
                      </td>
                    ))}
                    {actions && <td className="px-2 py-1 text-right">{actions(row)}</td>}
                  </tr>
                );
              })}
        </tbody>
      </table>
    </div>
  );
}
