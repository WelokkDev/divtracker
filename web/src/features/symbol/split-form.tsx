import { type FormEvent, useState } from "react";
import { decimal } from "@/api/client";
import { useEnterSplit } from "@/api/corporate-actions";
import { Button } from "@/components/ui/button";
import { ErrorText } from "@/components/ui/error-text";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

const EMPTY = { ex_date: "", new_shares: "", old_shares: "" };

export function SplitForm({ symbolId }: { symbolId: string }) {
  const [split, setSplit] = useState(EMPTY);
  const enter = useEnterSplit(symbolId);
  const ready =
    split.ex_date !== "" &&
    decimal.safeParse(split.new_shares.trim()).success &&
    decimal.safeParse(split.old_shares.trim()).success;

  function change(field: keyof typeof EMPTY, value: string) {
    setSplit((current) => ({ ...current, [field]: value }));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const entered = {
      ex_date: split.ex_date,
      new_shares: split.new_shares.trim(),
      old_shares: split.old_shares.trim(),
    };
    enter.mutate(entered, { onSuccess: () => setSplit(EMPTY) });
  }

  return (
    <form onSubmit={submit} className="space-y-2 border-t pt-3">
      <div>
        <h3 className="text-sm font-medium">Enter a split</h3>
        <p className="text-xs text-muted-foreground">
          For one the provider does not report. A 2-for-1 split is 2 new shares for 1 old.
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-2">
        <div className="w-40">
          <Field label="Ex-date">
            {(id) => (
              <Input
                id={id}
                type="date"
                value={split.ex_date}
                onChange={(event) => change("ex_date", event.target.value)}
              />
            )}
          </Field>
        </div>
        <div className="w-24">
          <Field label="New shares">
            {(id) => (
              <Input
                id={id}
                inputMode="decimal"
                value={split.new_shares}
                onChange={(event) => change("new_shares", event.target.value)}
              />
            )}
          </Field>
        </div>
        <span className="pb-1.5 text-sm text-muted-foreground">for</span>
        <div className="w-24">
          <Field label="Old shares">
            {(id) => (
              <Input
                id={id}
                inputMode="decimal"
                value={split.old_shares}
                onChange={(event) => change("old_shares", event.target.value)}
              />
            )}
          </Field>
        </div>
        <Button type="submit" disabled={!ready || enter.isPending}>
          {enter.isPending ? "Saving…" : "Add split"}
        </Button>
      </div>
      <ErrorText>{enter.error?.message}</ErrorText>
    </form>
  );
}
