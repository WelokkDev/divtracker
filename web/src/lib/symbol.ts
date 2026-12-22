export function makeSymbolId(symbol: string, currency: string): string {
  return `${symbol}_${currency}`;
}

export function symbolText({ symbol, currency }: { symbol: string; currency: string }): string {
  return `${symbol} ${currency}`;
}
