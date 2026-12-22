import { type FormEvent, useState } from "react";
import {
  type Portfolio,
  useCreateAccount,
  useCreatePortfolio,
  usePortfolios,
} from "@/api/portfolios";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorText } from "@/components/ui/error-text";
import { Input } from "@/components/ui/input";

type NameFormProps = {
  label: string;
  submitLabel: string;
  pending: boolean;
  error: Error | null;
  onSubmit: (name: string, done: () => void) => void;
};

function NameForm({ label, submitLabel, pending, error, onSubmit }: NameFormProps) {
  const [name, setName] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit(name.trim(), () => setName(""));
  }

  return (
    <form onSubmit={submit} className="space-y-1">
      <div className="flex max-w-sm gap-2">
        <Input
          aria-label={label}
          placeholder={label}
          maxLength={100}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <Button type="submit" variant="secondary" disabled={pending || name.trim() === ""}>
          {submitLabel}
        </Button>
      </div>
      <ErrorText>{error?.message}</ErrorText>
    </form>
  );
}

function PortfolioAccounts({ portfolio }: { portfolio: Portfolio }) {
  const create = useCreateAccount();
  return (
    <li className="space-y-2 py-3">
      <h3 className="text-sm font-medium">{portfolio.name}</h3>
      {portfolio.accounts.length === 0 ? (
        <p className="text-sm text-muted-foreground">No accounts yet.</p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {portfolio.accounts.map((account) => (
            <li key={account.id} className="rounded-md bg-secondary px-2 py-1 text-sm">
              {account.name}
            </li>
          ))}
        </ul>
      )}
      <NameForm
        label="Account name"
        submitLabel="Add account"
        pending={create.isPending}
        error={create.error}
        onSubmit={(name, done) =>
          create.mutate({ portfolioId: portfolio.id, name }, { onSuccess: done })
        }
      />
    </li>
  );
}

export function PortfoliosCard() {
  const portfolios = usePortfolios();
  const create = useCreatePortfolio();
  return (
    <Card
      title="Portfolios"
      description="Trades are held in accounts, and accounts are grouped into portfolios."
    >
      <ErrorText>{portfolios.error?.message}</ErrorText>
      {portfolios.data && portfolios.data.length > 0 && (
        <ul className="divide-y border-y">
          {portfolios.data.map((portfolio) => (
            <PortfolioAccounts key={portfolio.id} portfolio={portfolio} />
          ))}
        </ul>
      )}
      <NameForm
        label="Portfolio name"
        submitLabel="New portfolio"
        pending={create.isPending}
        error={create.error}
        onSubmit={(name, done) => create.mutate(name, { onSuccess: done })}
      />
    </Card>
  );
}
