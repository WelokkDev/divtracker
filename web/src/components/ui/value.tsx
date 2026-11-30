import { Unavailable } from "@/components/ui/unavailable";

type ValueProps = {
  value: string | null;
  format: (value: string) => string;
};

/** A formatted decimal, or unavailable. */
export function Value({ value, format }: ValueProps) {
  return value === null ? <Unavailable /> : format(value);
}
