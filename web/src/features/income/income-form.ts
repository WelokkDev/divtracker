import type { Currency } from "@/api/client";
import type { IncomeFact, IncomeInput, IncomeType } from "@/api/income";
import type { Listing } from "@/api/market";
import { makeSymbolId } from "@/lib/symbol";

export const TYPE_LABELS: Record<IncomeType, string> = {
  DIVIDEND: "Dividend",
  DISTRIBUTION: "Distribution",
  RETURN_OF_CAPITAL: "Return of capital",
  STOCK_DIVIDEND: "Stock dividend",
  PAYMENT_IN_LIEU: "Payment in lieu",
  INTEREST: "Interest",
  OTHER_INCOME: "Other income",
};

/** `currency` names the fact holding its own currency, for an amount that may be stated in
 * another currency than the payment. */
export type AmountSpec = { fact: IncomeFact; label: string; currency?: IncomeFact };

export type Shape = {
  /** At least one of these must be given. */
  required: readonly IncomeFact[];
  amounts: readonly AmountSpec[];
  /** Paid in a currency, which an FX rate converts. */
  paid: boolean;
  dates: boolean;
  securityOptional: boolean;
};

const WITHHOLDING: AmountSpec = {
  fact: "withholding_tax_amount",
  label: "Withholding tax",
  currency: "withholding_tax_currency",
};
const PER_SHARE: AmountSpec = { fact: "per_share_rate", label: "Per share" };

const CASH: Shape = {
  required: ["gross_amount", "net_amount"],
  amounts: [
    { fact: "gross_amount", label: "Gross" },
    WITHHOLDING,
    { fact: "net_amount", label: "Net" },
    PER_SHARE,
  ],
  paid: true,
  dates: true,
  securityOptional: false,
};

const NEUTRAL: Shape = {
  required: ["amount"],
  amounts: [{ fact: "amount", label: "Amount" }, WITHHOLDING],
  paid: true,
  dates: false,
  securityOptional: true,
};

/** What each type carries, as the server checks it. */
export const SHAPES: Record<IncomeType, Shape> = {
  DIVIDEND: CASH,
  DISTRIBUTION: CASH,
  PAYMENT_IN_LIEU: CASH,
  RETURN_OF_CAPITAL: {
    required: ["amount"],
    amounts: [{ fact: "amount", label: "Capital returned" }, PER_SHARE],
    paid: true,
    dates: true,
    securityOptional: false,
  },
  STOCK_DIVIDEND: {
    required: ["quantity"],
    amounts: [
      { fact: "quantity", label: "Shares received" },
      {
        fact: "reported_value_amount",
        label: "Value of the shares",
        currency: "reported_value_currency",
      },
      { fact: "cash_in_lieu_amount", label: "Cash in lieu", currency: "cash_in_lieu_currency" },
    ],
    paid: false,
    dates: false,
    securityOptional: false,
  },
  INTEREST: NEUTRAL,
  OTHER_INCOME: NEUTRAL,
};

export type IncomeForm = {
  account: string;
  type: IncomeType;
  listing: Listing | null;
  date: string;
  /** `null` until chosen, when `paidIn` follows the security. */
  currency: Currency | null;
  facts: Partial<Record<IncomeFact, string>>;
};

/** The payment's currency, and the default for an amount's own currency. */
export const paidIn = (form: IncomeForm): Currency =>
  form.currency ?? form.listing?.currency ?? "CAD";

/** The request, or `null` until it can be sent. Facts the type does not carry, and blank ones,
 * are left out rather than sent as 0. */
export function incomeBody(form: IncomeForm): IncomeInput | null {
  const shape = SHAPES[form.type];
  const given = (fact: IncomeFact) => form.facts[fact]?.trim() || undefined;
  const ready =
    form.account !== "" &&
    (form.listing !== null || shape.securityOptional) &&
    shape.required.some((fact) => given(fact) !== undefined);
  if (!ready) {
    return null;
  }
  const body: IncomeInput = {
    account_id: Number(form.account),
    event_type: form.type,
    date: form.date,
    symbol_id: form.listing ? makeSymbolId(form.listing.symbol, form.listing.currency) : undefined,
    currency: shape.paid ? paidIn(form) : undefined,
  };
  for (const { fact, currency } of shape.amounts) {
    body[fact] = given(fact);
    if (currency && body[fact] !== undefined) {
      body[currency] = given(currency) ?? paidIn(form);
    }
  }
  if (shape.dates) {
    body.ex_date = given("ex_date");
    body.pay_date = given("pay_date");
  }
  if (shape.paid && paidIn(form) === "USD") {
    body.fx_rate_to_cad = given("fx_rate_to_cad");
  }
  return body;
}
