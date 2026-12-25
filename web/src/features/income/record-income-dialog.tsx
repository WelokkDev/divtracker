import { type FormEvent, useState } from "react";
import { currency } from "@/api/client";
import {
  INCOME_TYPES,
  type Income,
  type IncomeFact,
  incomeTypeSchema,
  useRecordIncome,
} from "@/api/income";
import type { Portfolio } from "@/api/portfolios";
import { AccountSelect, onlyAccount } from "@/components/account-select";
import { AmountField } from "@/components/amount-field";
import { SymbolField } from "@/components/symbol-field";
import { Button } from "@/components/ui/button";
import { CurrencySelect } from "@/components/ui/currency-select";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { type IncomeForm, incomeBody, SHAPES, TYPE_LABELS } from "@/features/income/income-form";
import { latestDate, today } from "@/lib/dates";

type RecordIncomeDialogProps = {
  portfolios: readonly Portfolio[];
  onSaved: (income: Income) => void;
  onClose: () => void;
};

export function RecordIncomeDialog({ portfolios, onSaved, onClose }: RecordIncomeDialogProps) {
  const [form, setForm] = useState<IncomeForm>(() => ({
    account: onlyAccount(portfolios),
    type: "DIVIDEND",
    listing: null,
    date: today(),
    currency: "CAD",
    facts: {},
  }));
  const record = useRecordIncome(onSaved);
  const shape = SHAPES[form.type];
  const body = incomeBody(form);
  const fact = (name: IncomeFact) => form.facts[name] ?? "";
  const setFact = (name: IncomeFact, value: string) =>
    setForm({ ...form, facts: { ...form.facts, [name]: value } });
  const optional = (label: string, required = false) => (required ? label : `${label} (optional)`);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (body) {
      record.mutate(body);
    }
  }

  const factDate = (name: "ex_date" | "pay_date", label: string) => (
    <Field label={optional(label)}>
      {(id) => (
        <Input
          id={id}
          type="date"
          value={fact(name)}
          onChange={(event) => setFact(name, event.target.value)}
        />
      )}
    </Field>
  );

  return (
    <Dialog title="Record income" wide onClose={onClose}>
      <div className="space-y-4">
        <div className="grid grid-cols-2 items-start gap-3">
          <AccountSelect
            portfolios={portfolios}
            value={form.account}
            onChange={(account) => setForm({ ...form, account })}
          />
          <Field label="Type">
            {(id) => (
              <Select
                id={id}
                value={form.type}
                onChange={(event) =>
                  setForm({ ...form, type: incomeTypeSchema.parse(event.target.value) })
                }
              >
                {INCOME_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {TYPE_LABELS[type]}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </div>

        <div className="space-y-1">
          <p className="text-xs text-muted-foreground">
            {optional("Security", !shape.securityOptional)}
          </p>
          <SymbolField
            listing={form.listing}
            onChange={(listing) =>
              setForm({ ...form, listing, currency: listing?.currency ?? form.currency })
            }
          />
        </div>

        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-2 items-start gap-3">
            <Field label="Date">
              {(id) => (
                <Input
                  id={id}
                  type="date"
                  required
                  max={latestDate()}
                  value={form.date}
                  onChange={(event) => setForm({ ...form, date: event.target.value })}
                />
              )}
            </Field>
            {shape.paid && (
              <Field label="Paid in">
                {(id) => (
                  <CurrencySelect
                    id={id}
                    value={form.currency}
                    onChange={(value) => setForm({ ...form, currency: currency.parse(value) })}
                  />
                )}
              </Field>
            )}
            {shape.amounts.map(({ fact: name, label, currency: pair }) => (
              <AmountField
                key={name}
                label={optional(label, shape.required.includes(name))}
                value={fact(name)}
                onChange={(value) => setFact(name, value)}
                currency={
                  pair && {
                    value: fact(pair) || form.currency,
                    onChange: (value) => setFact(pair, value),
                  }
                }
              />
            ))}
            {shape.dates && factDate("ex_date", "Ex-date")}
            {shape.dates && factDate("pay_date", "Pay date")}
            {shape.paid && form.currency === "USD" && (
              <AmountField
                label={optional("FX rate to CAD")}
                value={fact("fx_rate_to_cad")}
                onChange={(value) => setFact("fx_rate_to_cad", value)}
              />
            )}
          </div>
          {shape.required.length > 1 && (
            <p className="text-xs text-muted-foreground">
              Enter the gross, the net, or both. With a withholding tax in the payment's currency, a
              missing one is worked out.
            </p>
          )}
          <ErrorText>{record.error?.message}</ErrorText>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" disabled={record.isPending} onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={!body || record.isPending}>
              {record.isPending ? "Saving…" : "Record income"}
            </Button>
          </div>
        </form>
      </div>
    </Dialog>
  );
}
