import { useSuspenseQuery } from "@tanstack/react-query";
import { getRouteApi, useNavigate } from "@tanstack/react-router";
import { Bookmark, Plus } from "lucide-react";
import { useState } from "react";
import {
  useCreateWatchlist,
  useDeleteWatchlist,
  useRenameWatchlist,
  watchlistsQuery,
} from "@/api/watchlist";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { AddSymbol } from "@/features/watchlist/add-symbol";
import { DeleteDialog } from "@/features/watchlist/delete-dialog";
import { ItemsTable } from "@/features/watchlist/items-table";
import { NameDialog } from "@/features/watchlist/name-dialog";
import { nextAfterDelete, resolveActiveId } from "@/features/watchlist/selection";
import { WatchlistTabs } from "@/features/watchlist/watchlist-tabs";

const route = getRouteApi("/watchlist");

type OpenDialog = "create" | "rename" | "delete" | null;

export function WatchlistPage() {
  const search = route.useSearch();
  const navigate = useNavigate();
  const { data: lists } = useSuspenseQuery(watchlistsQuery);
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const create = useCreateWatchlist();
  const rename = useRenameWatchlist();
  const remove = useDeleteWatchlist();

  const activeId = resolveActiveId(lists, search.list);
  const active = lists.find((list) => list.id === activeId);

  function select(id: number | null) {
    void navigate({ to: "/watchlist", search: { list: id ?? undefined }, replace: true });
  }

  function open(next: OpenDialog) {
    create.reset();
    rename.reset();
    remove.reset();
    setDialog(next);
  }

  const close = () => setDialog(null);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Watchlists"
        action={
          active && (
            <Button onClick={() => open("create")}>
              <Plus aria-hidden="true" />
              New list
            </Button>
          )
        }
      />

      {active ? (
        <>
          <WatchlistTabs
            lists={lists}
            activeId={active.id}
            onRename={() => open("rename")}
            onDelete={() => open("delete")}
          />
          <AddSymbol key={active.id} watchlistId={active.id} />
          <ItemsTable watchlist={active} />
        </>
      ) : (
        <EmptyState
          icon={Bookmark}
          title="No watchlists"
          description="Create a watchlist to start tracking symbols."
          action={<Button onClick={() => open("create")}>Create watchlist</Button>}
        />
      )}

      {dialog === "create" && (
        <NameDialog
          title="New watchlist"
          submitLabel="Create"
          initialName=""
          pending={create.isPending}
          error={create.error}
          onSubmit={(name) =>
            create.mutate(name, {
              onSuccess: (created) => {
                close();
                select(created.id);
              },
            })
          }
          onClose={close}
        />
      )}
      {dialog === "rename" && active && (
        <NameDialog
          title="Rename watchlist"
          submitLabel="Save"
          initialName={active.name}
          pending={rename.isPending}
          error={rename.error}
          onSubmit={(name) => rename.mutate({ id: active.id, name }, { onSuccess: close })}
          onClose={close}
        />
      )}
      {dialog === "delete" && active && (
        <DeleteDialog
          watchlist={active}
          pending={remove.isPending}
          error={remove.error}
          onConfirm={() => {
            const next = nextAfterDelete(lists, active.id);
            remove.mutate(active.id, {
              onSuccess: () => {
                close();
                select(next);
              },
            });
          }}
          onClose={close}
        />
      )}
    </div>
  );
}
