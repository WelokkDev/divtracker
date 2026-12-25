import { type FormEvent, useState } from "react";
import type { Currency } from "@/api/client";
import { currency } from "@/api/client";
import type { Listing } from "@/api/market";
import type { Portfolio } from "@/api/portfolios";
import {
  type Direction,
  directionSchema,
  type PostedTransfer,
  useRecordTransfer,
} from "@/api/transfers";
import { AccountSelect, onlyAccount } from "@/components/account-select";
import { AmountField } from "@/components/amount-field";
import { SymbolField } from "@/components/symbol-field";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Segment, Segmented } from "@/components/ui/segmented";
import { DIRECTION_LABELS } from "@/features/transfers/transfer-columns";
import { latestDate, today } from "@/lib/dates";
import { makeSymbolId } from "@/lib/symbol";

type RecordTransferDialogProps = {
  portfolios: readonly Portfolio[];
  onSaved: (transfer: PostedTransfer) => void;
  onClose: () => void;
};

const blankToUndefined = (value: string) => value.trim() || undefined;

export function RecordTransferDialog({ portfolios, onSaved, onClose }: RecordTransferDialogProps) {
  const [account, setAccount] = useState(() => onlyAccount(portfolios));
  const [listing, setListing] = useState<Listing | null>(null);
  const [direction, setDirection] = useState<Direction>("TRANSFER_IN");
  const [date, setDate] = useState(today);
  const [quantity, setQuantity] = useState("");
  const [basis, setBasis] = useState("");
  const [basisCurrency, setBasisCurrency] = useState<Currency | null>(null);
  const [acquired, setAcquired] = useState("");
  const [reference, setReference] = useState("");
  const [value, setValue] = useState("");
  const [valueCurrency, setValueCurrency] = useState<Currency | null>(null);
  const record = useRecordTransfer(onSaved);
  const ready = account !== "" && listing !== null && Number(quantity) > 0;
  /** Offered once a security is chosen, since it starts as the security's own. */
  const currencyOf = (chosen: Currency | null, choose: (next: Currency) => void) =>
    listing
      ? {
          value: chosen ?? listing.currency,
          onChange: (next: string) => choose(currency.parse(next)),
        }
      : undefined;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready) {
      return;
    }
    const amount = (text: string, chosen: Currency | null) => {
      const given = blankToUndefined(text);
      return given ? { amount: given, currency: chosen ?? listing.currency } : undefined;
    };
    const cost = amount(basis, basisCurrency);
    const market = amount(value, valueCurrency);
    record.mutate({
      account_id: Number(account),
      direction,
      symbol_id: makeSymbolId(listing.symbol, listing.currency),
      date,
      quantity,
      basis: cost?.amount,
      basis_currency: cost?.currency,
      acquired: blankToUndefined(acquired),
      reference: blankToUndefined(reference),
      market_value: market?.amount,
      market_value_currency: market?.currency,
    });
  }

  return (
    <Dialog title="Record transfer" wide onClose={onClose}>
      <div className="space-y-4">
        <AccountSelect portfolios={portfolios} value={account} onChange={setAccount} />
        <SymbolField listing={listing} onChange={setListing} />

        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-2 items-start gap-3">
            <div className="space-y-1">
              <p className="text-xs text-muted-foreground">Direction</p>
              <Segmented label="Direction">
                {directionSchema.options.map((option) => (
                  <Segment
                    key={option}
                    active={direction === option}
                    onClick={() => setDirection(option)}
                  >
                    {DIRECTION_LABELS[option]}
                  </Segment>
                ))}
              </Segmented>
            </div>
            <Field label="Date">
              {(id) => (
                <Input
                  id={id}
                  type="date"
                  required
                  max={latestDate()}
                  value={date}
                  onChange={(event) => setDate(event.target.value)}
                />
              )}
            </Field>
            <AmountField label="Quantity" required value={quantity} onChange={setQuantity} />
            <AmountField
              label="Total cost basis (optional)"
              value={basis}
              onChange={setBasis}
              currency={currencyOf(basisCurrency, setBasisCurrency)}
            />
            <Field label="First bought (optional)">
              {(id) => (
                <Input
                  id={id}
                  type="date"
                  max={date}
                  value={acquired}
                  onChange={(event) => setAcquired(event.target.value)}
                />
              )}
            </Field>
            <Field label="Reference (optional)">
              {(id) => (
                <Input
                  id={id}
                  maxLength={200}
                  placeholder="From or to"
                  value={reference}
                  onChange={(event) => setReference(event.target.value)}
                />
              )}
            </Field>
            <AmountField
              label="Market value (optional)"
              value={value}
              onChange={setValue}
              currency={currencyOf(valueCurrency, setValueCurrency)}
            />
          </div>
          <p className="text-xs text-muted-foreground">
            Each account records its own side: a move between two accounts is a transfer out of one
            and a transfer in to the other. A basis in the security's own currency is carried into
            the holding; otherwise its cost basis becomes unknown. A transfer out takes its share of
            the basis with it.
          </p>
          <ErrorText>{record.error?.message}</ErrorText>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" disabled={record.isPending} onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={!ready || record.isPending}>
              {record.isPending ? "Saving…" : "Record transfer"}
            </Button>
          </div>
        </form>
      </div>
    </Dialog>
  );
}
