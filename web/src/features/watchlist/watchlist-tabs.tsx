import { Link } from "@tanstack/react-router";
import { Pencil, Trash2 } from "lucide-react";
import type { Watchlist } from "@/api/watchlist";
import { Button } from "@/components/ui/button";
import { TabNav, tabClass } from "@/components/ui/tabs";

type WatchlistTabsProps = {
  lists: readonly Watchlist[];
  activeId: number;
  onRename: () => void;
  onDelete: () => void;
};

export function WatchlistTabs({ lists, activeId, onRename, onDelete }: WatchlistTabsProps) {
  return (
    <div className="flex items-center gap-1 border-b">
      <TabNav label="Watchlists">
        {lists.map((list) => {
          const active = list.id === activeId;
          return (
            <Link
              key={list.id}
              to="/watchlist"
              search={{ list: list.id }}
              replace
              aria-current={active ? "page" : undefined}
              className={tabClass(active)}
            >
              {list.name}
              <span className="rounded-full bg-secondary px-1.5 text-xs text-muted-foreground tabular-nums">
                {list.item_count}
              </span>
            </Link>
          );
        })}
      </TabNav>
      <Button variant="ghost" size="icon" aria-label="Rename watchlist" onClick={onRename}>
        <Pencil aria-hidden="true" />
      </Button>
      <Button variant="ghost" size="icon" aria-label="Delete watchlist" onClick={onDelete}>
        <Trash2 aria-hidden="true" />
      </Button>
    </div>
  );
}
