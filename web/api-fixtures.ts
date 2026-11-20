import type { IncomingMessage, ServerResponse } from "node:http";
import type { Plugin } from "vite";

/**
 * Answers the watchlist and market API from memory until the backend serves it.
 * On with `API_FIXTURES=1 npm run dev`; restarting Vite resets the data. Delete this file and
 * its line in `vite.config.ts` once the real endpoints exist.
 */

type Listing = { symbol: string; currency: "USD" | "CAD"; name: string };
type List = { id: number; name: string; items: string[] };

const LISTINGS: Listing[] = [
  { symbol: "MAPL", currency: "USD", name: "Maple Pipelines" },
  { symbol: "MAPL", currency: "CAD", name: "Maple Pipelines" },
  { symbol: "BRCH", currency: "CAD", name: "Birch Bank" },
  { symbol: "CDAR.B", currency: "CAD", name: "Cedar Telecom Class B" },
  { symbol: "OAKU", currency: "USD", name: "Oak Utilities" },
  { symbol: "ELMW", currency: "USD", name: "Elmwood Insurance" },
  { symbol: "SPRC", currency: "CAD", name: "Spruce Energy Income Fund" },
];

// SPRC_CAD has no quote, to show how a missing price looks.
const QUOTES: Record<string, { price: string; change_pct: string }> = {
  MAPL_USD: { price: "38.42", change_pct: "0.0081" },
  MAPL_CAD: { price: "52.67", change_pct: "0.0064" },
  BRCH_CAD: { price: "71.05", change_pct: "-0.0112" },
  "CDAR.B_CAD": { price: "24.18", change_pct: "0" },
  OAKU_USD: { price: "61.90", change_pct: "0.0147" },
  ELMW_USD: { price: "103.35", change_pct: "-0.0039" },
};

const symbolId = (listing: Listing) => `${listing.symbol}_${listing.currency}`;

function field(body: unknown, key: string): string {
  const value = typeof body === "object" && body !== null ? Reflect.get(body, key) : undefined;
  return typeof value === "string" ? value.trim() : "";
}

function item(id: string) {
  const listing = LISTINGS.find((candidate) => symbolId(candidate) === id);
  return {
    symbol_id: id,
    symbol: listing?.symbol ?? id,
    currency: listing?.currency ?? "USD",
    display_name: listing?.name ?? null,
    price: QUOTES[id]?.price ?? null,
    change_pct: QUOTES[id]?.change_pct ?? null,
  };
}

async function readJson(req: IncomingMessage): Promise<unknown> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
  }
  return text ? JSON.parse(text) : undefined;
}

function reply(res: ServerResponse, status: number, payload: unknown): void {
  res.statusCode = status;
  if (status === 204) {
    res.end();
    return;
  }
  res.setHeader("Content-Type", "application/json");
  res.end(JSON.stringify(payload));
}

export function apiFixtures(): Plugin {
  const lists: List[] = [
    {
      id: 1,
      name: "Income",
      items: ["MAPL_CAD", "BRCH_CAD", "SPRC_CAD", "OAKU_USD", "CDAR.B_CAD"],
    },
    { id: 2, name: "Growth", items: [] },
  ];
  let nextId = 3;
  const summary = (list: List) => ({ id: list.id, name: list.name, item_count: list.items.length });
  const badName = [422, { detail: "A name is 1 to 100 characters." }] as const;

  /** `null` means not a fixture route; the request goes on to the proxy. */
  function handle(method: string, path: string, body: unknown): readonly [number, unknown] | null {
    if (path === "/api/market/provider" && method === "GET") {
      return [200, { key: "demo", name: "Demo", synthetic: true }];
    }
    if (path === "/api/market/lookup" && method === "POST") {
      const symbol = field(body, "symbol").toUpperCase();
      return [200, LISTINGS.filter((listing) => listing.symbol === symbol)];
    }
    if (path === "/api/watchlists") {
      if (method === "GET") {
        return [200, lists.map(summary)];
      }
      if (method === "POST") {
        const name = field(body, "name");
        if (name.length < 1 || name.length > 100) {
          return badName;
        }
        const list = { id: nextId++, name, items: [] };
        lists.push(list);
        return [201, summary(list)];
      }
    }

    const match = /^\/api\/watchlists\/(\d+)(\/items(?:\/([^/]+))?)?$/.exec(path);
    if (match === null) {
      return null;
    }
    const list = lists.find((candidate) => candidate.id === Number(match[1]));
    if (list === undefined) {
      return [404, { detail: "Watchlist not found" }];
    }
    const [, , items, encodedId] = match;

    if (items === undefined && method === "PUT") {
      const name = field(body, "name");
      if (name.length < 1 || name.length > 100) {
        return badName;
      }
      list.name = name;
      return [200, summary(list)];
    }
    if (items === undefined && method === "DELETE") {
      lists.splice(lists.indexOf(list), 1);
      return [204, null];
    }
    if (items !== undefined && encodedId === undefined && method === "GET") {
      return [200, list.items.map(item)];
    }
    if (items !== undefined && encodedId === undefined && method === "POST") {
      const id = field(body, "symbol_id").toUpperCase();
      if (list.items.includes(id)) {
        return [409, { detail: "Already on this watchlist" }];
      }
      if (!LISTINGS.some((listing) => symbolId(listing) === id)) {
        return [404, { detail: `${id} is not listed by Demo` }];
      }
      list.items.push(id);
      return [201, item(id)];
    }
    if (encodedId !== undefined && method === "DELETE") {
      const id = decodeURIComponent(encodedId).toUpperCase();
      if (!list.items.includes(id)) {
        return [404, { detail: "Not in watchlist" }];
      }
      list.items = list.items.filter((existing) => existing !== id);
      return [204, null];
    }
    return [405, { detail: "Method not allowed" }];
  }

  return {
    name: "api-fixtures",
    apply: "serve",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const path = (req.url ?? "").split("?")[0] ?? "";
        if (!path.startsWith("/api/")) {
          next();
          return;
        }
        readJson(req)
          .then((body) => {
            const result = handle(req.method ?? "GET", path, body);
            if (result === null) {
              next();
            } else {
              reply(res, result[0], result[1]);
            }
          })
          .catch(next);
      });
    },
  };
}
