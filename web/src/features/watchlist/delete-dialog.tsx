import type { Watchlist } from "@/api/watchlist";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";

type DeleteDialogProps = {
  watchlist: Watchlist;
  pending: boolean;
  error: Error | null;
  onConfirm: () => void;
  onClose: () => void;
};

export function DeleteDialog({ watchlist, ...dialog }: DeleteDialogProps) {
  const count = watchlist.item_count;
  return (
    <ConfirmDialog title={`Delete “${watchlist.name}”?`} confirmLabel="Delete" {...dialog}>
      {count === 0
        ? "The list is empty."
        : `It holds ${count} ${count === 1 ? "symbol" : "symbols"}.`}{" "}
      Prices and history are not affected.
    </ConfirmDialog>
  );
}
