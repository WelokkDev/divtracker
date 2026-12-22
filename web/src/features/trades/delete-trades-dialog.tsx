import { ConfirmDialog } from "@/components/ui/confirm-dialog";

type DeleteTradesDialogProps = {
  count: number | "all";
  pending: boolean;
  error: Error | null;
  onConfirm: () => void;
  onClose: () => void;
};

export function DeleteTradesDialog({ count, ...dialog }: DeleteTradesDialogProps) {
  const what =
    count === "all" ? "every trade" : count === 1 ? "this trade" : `these ${count} trades`;
  return (
    <ConfirmDialog title={`Delete ${what}?`} confirmLabel="Delete" {...dialog}>
      {count === "all" ? "Filters do not apply: every account is cleared. " : ""}
      Holdings and realized P&L are worked out again without them. This cannot be undone.
    </ConfirmDialog>
  );
}
