export function makeSymbolId(symbol: string, currency: string): string {
  return `${symbol}_${currency}`;
}
