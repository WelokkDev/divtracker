import { type FormEvent, useState } from "react";
import type { Listing } from "@/api/market";
import type { Portfolio } from "@/api/portfolios";
import { type PostedTrade, type Side, useEnterTrade } from "@/api/trades";
import { AccountSelect, onlyAccount } from "@/components/account-select";
import { AmountField } from "@/components/amount-field";
import { SymbolField } from "@/components/symbol-field";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Segment, Segmented } from "@/components/ui/segmented";
import { latestDate, today } from "@/lib/dates";

const positive = (value: string) => Number(value) > 0;

type AddTradeDialogProps = {
  portfolios: readonly Portfolio[];
  onSaved: (trade: PostedTrade) => void;
  onClose: () => void;
};

export function AddTradeDialog({ portfolios, onSaved, onClose }: AddTradeDialogProps) {
  const [account, setAccount] = useState(() => onlyAccount(portfolios));
  const [listing, setListing] = useState<Listing | null>(null);
  const [side, setSide] = useState<Side>("BUY");
  const [date, setDate] = useState(today);
  const [quantity, setQuantity] = useState("");
  const [price, setPrice] = useState("");
  const [commission, setCommission] = useState("0");
  const [fx, setFx] = useState("");
  const enter = useEnterTrade(onSaved);
  const ready = account !== "" && listing !== null && positive(quantity) && positive(price);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready) {
      return;
    }
    enter.mutate({
      account_id: Number(account),
      symbol: listing.symbol,
      currency: listing.currency,
      side,
      trade_date: date,
      quantity,
      price,
      commission: commission.trim() || "0",
      fx_rate_to_cad: listing.currency === "USD" && fx.trim() ? fx.trim() : undefined,
    });
  }

  return (
    <Dialog title="Add trade" wide onClose={onClose}>
      <div className="space-y-4">
        <AccountSelect portfolios={portfolios} value={account} onChange={setAccount} />
        <SymbolField listing={listing} onChange={setListing} />

        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-2 items-start gap-3">
            <div className="space-y-1">
              <p className="text-xs text-muted-foreground">Side</p>
              <Segmented label="Side">
                {(["BUY", "SELL"] as const).map((option) => (
                  <Segment key={option} active={side === option} onClick={() => setSide(option)}>
                    {option}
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
            <AmountField label="Quantity" value={quantity} onChange={setQuantity} required />
            <AmountField
              label={`Price${listing ? ` (${listing.currency})` : ""}`}
              value={price}
              onChange={setPrice}
              required
            />
            <AmountField label="Commission" value={commission} onChange={setCommission} />
            {listing?.currency === "USD" && (
              <AmountField
                label="FX rate to CAD"
                placeholder="That day's close"
                value={fx}
                onChange={setFx}
              />
            )}
          </div>
          <ErrorText>{enter.error?.message}</ErrorText>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" disabled={enter.isPending} onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={!ready || enter.isPending}>
              {enter.isPending ? "Saving…" : "Add trade"}
            </Button>
          </div>
        </form>
      </div>
    </Dialog>
  );
}
