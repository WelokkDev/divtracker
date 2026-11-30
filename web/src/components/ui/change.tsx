import { Signed } from "@/components/ui/signed";
import { Unavailable } from "@/components/ui/unavailable";
import { formatPercent } from "@/lib/format";

/** A signed, coloured percentage change, or unavailable. */
export function Change({ value }: { value: string | null }) {
  if (value === null) {
    return <Unavailable />;
  }
  return <Signed value={value}>{formatPercent(value, { signed: true })}</Signed>;
}
