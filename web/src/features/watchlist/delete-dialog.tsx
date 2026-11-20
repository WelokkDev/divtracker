import type { Watchlist } from "@/api/watchlist";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";

type DeleteDialogProps = {
  watchlist: Watchlist;
  pending: boolean;
  error: Error | null;
  onConfirm: () => void;
  onClose: () => void;
};

export function DeleteDialog({ watchlist, pending, error, onConfirm, onClose }: DeleteDialogProps) {
  const count = watchlist.item_count;
  return (
    <Dialog title={`Delete “${watchlist.name}”?`} onClose={onClose}>
      <div className="space-y-4">
        <p className="text-sm text-muted-foreground">
          {count === 0
            ? "The list is empty."
            : `It holds ${count} ${count === 1 ? "symbol" : "symbols"}.`}{" "}
          Prices and history are not affected.
        </p>
        <ErrorText>{error?.message}</ErrorText>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="destructive" disabled={pending} onClick={onConfirm}>
            Delete
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
