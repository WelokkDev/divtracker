export type Sort<K extends string> = { key: K; desc: boolean };

export function nextSort<K extends string>(sort: Sort<K> | null, key: K): Sort<K> | null {
  if (sort?.key !== key) {
    return { key, desc: false };
  }
  return sort.desc ? null : { key, desc: true };
}

/** Missing values sort last in both directions. */
export function sortRows<T, K extends string>(
  rows: readonly T[],
  sort: Sort<K> | null,
  value: (row: T, key: K) => string | number | null,
): readonly T[] {
  if (sort === null) {
    return rows;
  }
  return rows.toSorted((a, b) => {
    const x = value(a, sort.key);
    const y = value(b, sort.key);
    if (x === null || y === null) {
      return x === y ? 0 : x === null ? 1 : -1;
    }
    const order =
      typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
    return sort.desc ? -order : order;
  });
}
