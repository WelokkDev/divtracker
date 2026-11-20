import { type FormEvent, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";
import { Input } from "@/components/ui/input";
import { isValidName, NAME_MAX } from "@/features/watchlist/selection";

type NameDialogProps = {
  title: string;
  submitLabel: string;
  initialName: string;
  pending: boolean;
  error: Error | null;
  onSubmit: (name: string) => void;
  onClose: () => void;
};

export function NameDialog(props: NameDialogProps) {
  const [name, setName] = useState(props.initialName);
  const valid = isValidName(name);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) {
      props.onSubmit(name.trim());
    }
  }

  return (
    <Dialog title={props.title} onClose={props.onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Input
          aria-label="Name"
          value={name}
          maxLength={NAME_MAX}
          onChange={(event) => setName(event.target.value)}
          onFocus={(event) => event.target.select()}
        />
        <ErrorText>{props.error?.message}</ErrorText>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={props.onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={!valid || props.pending}>
            {props.submitLabel}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
