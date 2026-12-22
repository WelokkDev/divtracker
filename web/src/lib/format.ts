const MONEY = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const QUANTITY = new Intl.NumberFormat(undefined, { maximumFractionDigits: 6 });

const PER_SHARE = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 4,
  maximumFractionDigits: 4,
});

const PERCENT = new Intl.NumberFormat(undefined, {
  style: "percent",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const SIGNED_PERCENT = new Intl.NumberFormat(undefined, {
  style: "percent",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  signDisplay: "exceptZero",
});

export function formatMoney(value: string): string {
  return MONEY.format(Number(value));
}

export function formatQuantity(value: string): string {
  return QUANTITY.format(Number(value));
}

/** A dividend per share or an FX rate, which often run to four places. */
export function formatPerShare(value: string): string {
  return PER_SHARE.format(Number(value));
}

export function formatPercent(fraction: string, { signed = false } = {}): string {
  return (signed ? SIGNED_PERCENT : PERCENT).format(Number(fraction));
}

export function formatAccount(portfolio: string, account: string): string {
  return `${portfolio} · ${account}`;
}

/** "2-for-1", or "1-for-10 reverse" when shares are consolidated. */
export function formatSplit(oldShares: string, newShares: string): string {
  const label = `${newShares}-for-${oldShares}`;
  return Number(newShares) < Number(oldShares) ? `${label} reverse` : label;
}
