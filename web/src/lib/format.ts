const PRICE = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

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

export function formatPrice(value: string): string {
  return PRICE.format(Number(value));
}

/** A dividend per share, which often runs to four places. */
export function formatPerShare(value: string): string {
  return PER_SHARE.format(Number(value));
}

export function formatPercent(fraction: string, { signed = false } = {}): string {
  return (signed ? SIGNED_PERCENT : PERCENT).format(Number(fraction));
}

/** "2-for-1", or "1-for-10 reverse" when shares are consolidated. */
export function formatSplit(oldShares: string, newShares: string): string {
  const label = `${newShares}-for-${oldShares}`;
  return Number(newShares) < Number(oldShares) ? `${label} reverse` : label;
}
