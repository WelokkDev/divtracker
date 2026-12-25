import type { Portfolio } from "@/api/portfolios";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";

type AccountSelectProps = {
  portfolios: readonly Portfolio[];
  value: string;
  onChange: (accountId: string) => void;
};

export function AccountSelect({ portfolios, value, onChange }: AccountSelectProps) {
  return (
    <Field label="Account">
      {(id) => (
        <Select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
          <option value="" disabled>
            Choose an account
          </option>
          {portfolios.map((portfolio) => (
            <optgroup key={portfolio.id} label={portfolio.name}>
              {portfolio.accounts.map((account) => (
                <option key={account.id} value={account.id}>
                  {account.name}
                </option>
              ))}
            </optgroup>
          ))}
        </Select>
      )}
    </Field>
  );
}

export function onlyAccount(portfolios: readonly Portfolio[]): string {
  const accounts = portfolios.flatMap((portfolio) => portfolio.accounts);
  return accounts.length === 1 ? String(accounts[0]?.id) : "";
}
