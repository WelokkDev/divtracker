import { useMutation, useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { getJson, sendJson } from "@/api/client";

const providerSchema = z.object({
  key: z.string(),
  name: z.string(),
  synthetic: z.boolean(),
});

const listingSchema = z.object({
  symbol: z.string(),
  currency: z.enum(["USD", "CAD"]),
  name: z.string().nullable(),
});

export type Listing = z.infer<typeof listingSchema>;

export function useProvider() {
  return useQuery({
    queryKey: ["market", "provider"],
    queryFn: () => getJson("/market/provider", providerSchema),
    staleTime: Number.POSITIVE_INFINITY,
  });
}

/** A POST because it calls the provider. */
export function useLookup() {
  return useMutation({
    mutationFn: (symbol: string) =>
      sendJson("POST", "/market/lookup", { symbol }, z.array(listingSchema)),
  });
}
