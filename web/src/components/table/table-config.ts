import type { ReactNode } from "react";
import { useState } from "react";
import { z } from "zod";
import { MAX_SORTS, type Sort } from "@/lib/sort";

export type Column<T> = {
  id: string;
  header: string;
  cell: (row: T) => ReactNode;
  align?: "right";
  sortable?: boolean;
  /** Hidden on phones. */
  wide?: boolean;
};

export type Preset = { id: string; label: string; hidden: readonly string[] };

const storedSchema = z.object({
  preset: z.string().nullable(),
  hidden: z.array(z.string()),
  sort: z.array(z.object({ key: z.string(), desc: z.boolean() })).max(MAX_SORTS),
});

type Stored = z.infer<typeof storedSchema>;

export type TableConfig<T> = {
  columns: readonly Column<T>[];
  presets: readonly Preset[];
  preset: string | null;
  hidden: ReadonlySet<string>;
  visible: Column<T>[];
  sort: Sort[];
  setSort: (sort: Sort[]) => void;
  toggle: (id: string) => void;
  applyPreset: (preset: Preset) => void;
  reset: () => void;
};

function load(key: string, fallback: Stored): Stored {
  const parsed = storedSchema.safeParse(JSON.parse(localStorage.getItem(key) ?? "null"));
  return parsed.success ? parsed.data : fallback;
}

/** The first preset is the default. A stored column or sort key the table no longer has is
 * ignored. */
export function useTableConfig<T>(
  table: string,
  columns: readonly Column<T>[],
  presets: readonly Preset[],
  defaultSort: Sort[] = [],
): TableConfig<T> {
  const key = `divtracker.table.${table}`;
  const fallback: Stored = {
    preset: presets[0]?.id ?? null,
    hidden: [...(presets[0]?.hidden ?? [])],
    sort: defaultSort,
  };
  const [stored, setStored] = useState(() => load(key, fallback));

  function save(next: Stored) {
    setStored(next);
    localStorage.setItem(key, JSON.stringify(next));
  }

  const sortable = new Set(columns.filter((column) => column.sortable).map((column) => column.id));
  return {
    columns,
    presets,
    preset: stored.preset,
    hidden: new Set(stored.hidden),
    visible: columns.filter((column) => !stored.hidden.includes(column.id)),
    sort: stored.sort.filter((sort) => sortable.has(sort.key)),
    setSort: (sort: Sort[]) => save({ ...stored, sort }),
    toggle: (id: string) =>
      save({
        ...stored,
        preset: null,
        hidden: stored.hidden.includes(id)
          ? stored.hidden.filter((hidden) => hidden !== id)
          : [...stored.hidden, id],
      }),
    applyPreset: (preset: Preset) =>
      save({ ...stored, preset: preset.id, hidden: [...preset.hidden] }),
    reset: () => save(fallback),
  };
}
