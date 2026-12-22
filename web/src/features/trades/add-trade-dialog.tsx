import { X } from "lucide-react";
import { type FormEvent, useState } from "react";
import type { Listing } from "@/api/market";
import type { Portfolio } from "@/api/portfolios";
import { type PostedTrade, type Side, useEnterTrade } from "@/api/trades";
import { SymbolLabel } from "@/components/symbol-label";
import { SymbolPicker } from "@/components/symbol-picker";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Segment, Segmented } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";

/** The server refuses a trade dated after this, today in UTC. */
const latestDate = () => new Date().toISOString().slice(0, 10);

/** Today on this device, so an evening trade is not dated tomorrow, and never past `latestDate`. */
function today(): string {
  const local = new Date().toLocaleDateString("en-CA");
  const latest = latestDate();
  return local.localeCompare(latest) < 0 ? local : latest;
}

const positive = (value: string) => Number(value) > 0;

type AddTradeDialogProps = {
  portfolios: readonly Portfolio[];
  onSaved: (trade: PostedTrade) => void;
  onClose: () => void;
};

export function AddTradeDialog({ portfolios, onSaved, onClose }: AddTradeDialogProps) {
  const accounts = portfolios.flatMap((portfolio) => portfolio.accounts);
  const [account, setAccount] = useState(accounts.length === 1 ? String(accounts[0]?.id) : "");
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
        <Field label="Account">
          {(id) => (
            <Select id={id} value={account} onChange={(event) => setAccount(event.target.value)}>
              <option value="" disabled>
                Choose an account
              </option>
              {portfolios.map((portfolio) => (
                <optgroup key={portfolio.id} label={portfolio.name}>
                  {portfolio.accounts.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </optgroup>
              ))}
            </Select>
          )}
        </Field>

        {listing ? (
          <div className="flex items-center gap-2 text-sm">
            <SymbolLabel symbol={listing.symbol} currency={listing.currency} />
            <span className="min-w-0 truncate text-muted-foreground">{listing.name}</span>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Change symbol"
              onClick={() => setListing(null)}
            >
              <X aria-hidden="true" />
            </Button>
          </div>
        ) : (
          <SymbolPicker actionLabel="Choose" onPick={setListing} />
        )}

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
            <Field label="Quantity">
              {(id) => (
                <Input
                  id={id}
                  inputMode="decimal"
                  required
                  value={quantity}
                  onChange={(event) => setQuantity(event.target.value)}
                />
              )}
            </Field>
            <Field label={`Price${listing ? ` (${listing.currency})` : ""}`}>
              {(id) => (
                <Input
                  id={id}
                  inputMode="decimal"
                  required
                  value={price}
                  onChange={(event) => setPrice(event.target.value)}
                />
              )}
            </Field>
            <Field label="Commission">
              {(id) => (
                <Input
                  id={id}
                  inputMode="decimal"
                  value={commission}
                  onChange={(event) => setCommission(event.target.value)}
                />
              )}
            </Field>
            {listing?.currency === "USD" && (
              <Field label="FX rate to CAD">
                {(id) => (
                  <Input
                    id={id}
                    inputMode="decimal"
                    placeholder="That day's close"
                    value={fx}
                    onChange={(event) => setFx(event.target.value)}
                  />
                )}
              </Field>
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
