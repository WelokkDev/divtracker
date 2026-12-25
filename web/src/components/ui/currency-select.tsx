import { currency } from "@/api/client";
import { Select } from "@/components/ui/select";

type CurrencySelectProps = {
  id?: string;
  label?: string;
  value: string;
  onChange: (value: string) => void;
};

export function CurrencySelect({ id, label, value, onChange }: CurrencySelectProps) {
  return (
    <Select
      id={id}
      aria-label={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    >
      {currency.options.map((option) => (
        <option key={option}>{option}</option>
      ))}
    </Select>
  );
}
