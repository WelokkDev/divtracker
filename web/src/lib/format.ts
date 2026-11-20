const PRICE = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const PERCENT = new Intl.NumberFormat(undefined, {
  style: "percent",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  signDisplay: "exceptZero",
});

export function formatPrice(value: string): string {
  return PRICE.format(Number(value));
}

export function formatPercent(fraction: string): string {
  return PERCENT.format(Number(fraction));
}
