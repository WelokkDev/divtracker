import { PowerOff } from "lucide-react";
import { useState } from "react";
import { type InstrumentDetail, useSetActive } from "@/api/market";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { ErrorText } from "@/components/ui/error-text";
import { symbolText } from "@/lib/symbol";

export function DeactivateButton({ instrument }: { instrument: InstrumentDetail }) {
  const [open, setOpen] = useState(false);
  const setActive = useSetActive(instrument.symbol_id);
  return (
    <>
      <Button variant="ghost" onClick={() => setOpen(true)}>
        <PowerOff aria-hidden="true" />
        Deactivate
      </Button>
      {open && (
        <ConfirmDialog
          title={`Deactivate ${symbolText(instrument)}?`}
          confirmLabel="Deactivate"
          pending={setActive.isPending}
          error={setActive.error}
          onConfirm={() => setActive.mutate(false, { onSuccess: () => setOpen(false) })}
          onClose={() => setOpen(false)}
        >
          Use this when the provider's data for it is wrong. Its price, history, dividends, splits
          and profile stop refreshing. What is stored stays, and you can reactivate it at any time.
        </ConfirmDialog>
      )}
    </>
  );
}

export function InactiveNotice({ instrument }: { instrument: InstrumentDetail }) {
  const setActive = useSetActive(instrument.symbol_id);
  return (
    <div className="space-y-2 rounded-lg border border-negative/40 p-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <p className="min-w-0 flex-1 text-sm">
          Deactivated. Nothing about it is fetched; what you see was stored before.
        </p>
        <Button disabled={setActive.isPending} onClick={() => setActive.mutate(true)}>
          Reactivate
        </Button>
      </div>
      <ErrorText>{setActive.error?.message}</ErrorText>
    </div>
  );
}
