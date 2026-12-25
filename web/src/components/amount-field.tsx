import { CurrencySelect } from "@/components/ui/currency-select";
import { ErrorText } from "@/components/ui/error-text";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

/** A comma is refused rather than guessed at: it can mark thousands or decimals. */
const PLAIN_NUMBER = String.raw`\s*(\d+\.?\d*|\.\d+)?\s*`;
const isPlainNumber = (value: string) => new RegExp(`^${PLAIN_NUMBER}$`).test(value);

type AmountFieldProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
  placeholder?: string;
  /** For an amount stated in a currency of its own. */
  currency?: { value: string; onChange: (value: string) => void };
};

/** A decimal typed as text, so it reaches the server exactly as entered. */
export function AmountField({
  label,
  value,
  onChange,
  required,
  placeholder,
  currency,
}: AmountFieldProps) {
  return (
    <Field label={label}>
      {(id) => (
        <>
          <div className="flex gap-2">
            <Input
              id={id}
              inputMode="decimal"
              pattern={PLAIN_NUMBER}
              required={required}
              placeholder={placeholder}
              value={value}
              onChange={(event) => onChange(event.target.value)}
            />
            {currency && (
              <CurrencySelect
                label={`${label} currency`}
                value={currency.value}
                onChange={currency.onChange}
              />
            )}
          </div>
          {!isPlainNumber(value) && (
            <ErrorText>Enter a plain number, such as 1000 or 12.50.</ErrorText>
          )}
        </>
      )}
    </Field>
  );
}
