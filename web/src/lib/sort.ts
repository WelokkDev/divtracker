export type Sort = { key: string; desc: boolean };

export const MAX_SORTS = 3;

/** Ascending, then descending, then unsorted. With `add`, `key` joins the others instead of
 * replacing them, up to `MAX_SORTS`. */
export function nextSorts(sorts: readonly Sort[], key: string, add = false): Sort[] {
  const current = sorts.find((sort) => sort.key === key);
  const others = add ? sorts.filter((sort) => sort.key !== key) : [];
  if (current === undefined) {
    return [...others, { key, desc: false }].slice(-MAX_SORTS);
  }
  if (current.desc) {
    return others;
  }
  const flipped = { key, desc: true };
  return add ? sorts.map((sort) => (sort.key === key ? flipped : sort)) : [flipped];
}

export function numeric(value: string | null): number | null {
  return value === null ? null : Number(value);
}

/** Missing values sort last in both directions. */
export function sortRows<T>(
  rows: readonly T[],
  sorts: readonly Sort[],
  value: (row: T, key: string) => string | number | null,
): readonly T[] {
  if (sorts.length === 0) {
    return rows;
  }
  return rows.toSorted((a, b) => {
    for (const sort of sorts) {
      const order = compare(value(a, sort.key), value(b, sort.key), sort.desc);
      if (order !== 0) {
        return order;
      }
    }
    return 0;
  });
}

function compare(x: string | number | null, y: string | number | null, desc: boolean): number {
  if (x === null || y === null) {
    return x === y ? 0 : x === null ? 1 : -1;
  }
  const order =
    typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
  return desc ? -order : order;
}
