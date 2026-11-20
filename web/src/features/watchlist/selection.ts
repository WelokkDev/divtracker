import type { Watchlist } from "@/api/watchlist";

export const NAME_MAX = 100;

export function isValidName(name: string): boolean {
  const length = name.trim().length;
  return length >= 1 && length <= NAME_MAX;
}

export function resolveActiveId(lists: readonly Watchlist[], requested?: number): number | null {
  if (requested !== undefined && lists.some((list) => list.id === requested)) {
    return requested;
  }
  return lists[0]?.id ?? null;
}

export function nextAfterDelete(lists: readonly Watchlist[], id: number): number | null {
  const index = lists.findIndex((list) => list.id === id);
  const rest = lists.filter((list) => list.id !== id);
  if (index === -1) {
    return rest[0]?.id ?? null;
  }
  return (rest[index] ?? rest[index - 1])?.id ?? null;
}
