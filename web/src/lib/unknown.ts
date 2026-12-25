import type { Unknown } from "@/api/unknown";
import { symbolText } from "@/lib/symbol";

const ENTRIES: Record<NonNullable<Unknown["kind"]>, string> = {
  BUY: "purchase",
  SELL: "sale",
  TRANSFER_IN: "transfer in",
  TRANSFER_OUT: "transfer out",
  STOCK_DIVIDEND: "stock dividend",
  RETURN_OF_CAPITAL: "return of capital",
};

/** What happened and how to fix it. `currency` is the instrument's. */
export function unknownReason({ cause, date, kind }: Unknown, currency: string): string {
  const entry = `The ${kind === null ? "entry" : ENTRIES[kind]} on ${date}`;
  switch (cause) {
    case "overdrawn":
      return `${entry} takes out more shares than were held. Add what is missing before it, or delete it and enter it again.`;
    case "split":
      return `Reports disagree about a split on ${date}. Settle it on the symbol page.`;
    case "unreadable":
      return `${entry} cannot be read. Delete it and enter it again.`;
    case "amount":
      return `${entry} has no amount in ${currency}.`;
    case "rate":
      return `${entry} has no FX rate.`;
  }
}

type Posted = {
  symbol: string;
  currency: string;
  account_name: string;
  position_quantity: string | null;
  unknown: Unknown | null;
};

/** A warning when the entry left the position's quantity unknown. */
export function positionWarning(entry: Posted): string | null {
  if (entry.position_quantity !== null || entry.unknown === null) {
    return null;
  }
  const reason = unknownReason(entry.unknown, entry.currency);
  return `The quantity of ${symbolText(entry)} in ${entry.account_name} is unknown. ${reason}`;
}
