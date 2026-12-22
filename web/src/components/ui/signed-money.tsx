import { Signed } from "@/components/ui/signed";
import { Unavailable } from "@/components/ui/unavailable";
import { formatMoney } from "@/lib/format";

export function SignedMoney({ value }: { value: string | null }) {
  if (value === null) {
    return <Unavailable />;
  }
  return <Signed value={value}>{formatMoney(value)}</Signed>;
}
