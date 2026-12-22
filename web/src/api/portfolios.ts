import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { getJson, sendJson } from "@/api/client";
import { formatAccount } from "@/lib/format";

const accountSchema = z.object({ id: z.number().int(), name: z.string() });

const portfolioSchema = z.object({
  id: z.number().int(),
  name: z.string(),
  accounts: z.array(accountSchema),
});

export type Portfolio = z.infer<typeof portfolioSchema>;

const KEY = ["portfolios"] as const;

export function usePortfolios() {
  return useQuery({
    queryKey: KEY,
    queryFn: () => getJson("/portfolios", z.array(portfolioSchema)),
  });
}

export function accountOptions(portfolios: readonly Portfolio[]) {
  return portfolios.flatMap((portfolio) =>
    portfolio.accounts.map((account) => ({
      value: String(account.id),
      label: formatAccount(portfolio.name, account.name),
    })),
  );
}

export function useCreatePortfolio() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => sendJson("POST", "/portfolios", { name }, portfolioSchema),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
}

export function useCreateAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ portfolioId, name }: { portfolioId: number; name: string }) =>
      sendJson("POST", `/portfolios/${portfolioId}/accounts`, { name }, accountSchema),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
}
