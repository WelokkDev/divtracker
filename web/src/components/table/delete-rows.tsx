import { Trash2 } from "lucide-react";
import { useState } from "react";
import { useDeleteActivities } from "@/api/activities";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";

type DeleteRowsProps = {
  path: Parameters<typeof useDeleteActivities>[0];
  noun: { one: string; many: string };
  consequence: string;
  selected: readonly number[];
  onDeleted: () => void;
};

export function DeleteRows({ path, noun, consequence, selected, onDeleted }: DeleteRowsProps) {
  const [confirming, setConfirming] = useState<"selected" | "all" | null>(null);
  const remove = useDeleteActivities(path, () => {
    setConfirming(null);
    onDeleted();
  });

  function confirm(next: "selected" | "all") {
    remove.reset();
    setConfirming(next);
  }

  const count = selected.length;
  const what =
    confirming === "all"
      ? `every ${noun.one}`
      : count === 1
        ? `this ${noun.one}`
        : `these ${count} ${noun.many}`;
  return (
    <>
      <Button variant="secondary" disabled={count === 0} onClick={() => confirm("selected")}>
        <Trash2 aria-hidden="true" />
        Delete selected{count > 0 ? ` (${count})` : ""}
      </Button>
      <Button variant="ghost" onClick={() => confirm("all")}>
        Delete all
      </Button>
      {confirming && (
        <ConfirmDialog
          title={`Delete ${what}?`}
          confirmLabel="Delete"
          pending={remove.isPending}
          error={remove.error}
          onConfirm={() =>
            remove.mutate(confirming === "all" ? { all: true } : { ids: [...selected] })
          }
          onClose={() => setConfirming(null)}
        >
          {confirming === "all" ? "Filters do not apply: every account is cleared. " : ""}
          {consequence} This cannot be undone.
        </ConfirmDialog>
      )}
    </>
  );
}
