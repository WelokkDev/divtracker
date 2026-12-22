import { z } from "zod";

/** A non-2xx response. The message is the server's `detail` when it sent one. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export const decimal = z.string().regex(/^-?\d+(\.\d+)?$/);

export const currency = z.enum(["USD", "CAD"]);
export type Currency = z.infer<typeof currency>;

export const plainDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);

const errorBody = z.object({
  detail: z.union([
    z.string(),
    z.array(z.object({ loc: z.array(z.union([z.string(), z.number()])), msg: z.string() })),
  ]),
});

function errorMessage(body: unknown): string {
  const parsed = errorBody.safeParse(body);
  if (!parsed.success) {
    return "The server did not say what went wrong.";
  }
  const { detail } = parsed.data;
  if (typeof detail === "string") {
    return detail;
  }
  return detail.map((error) => `${error.loc.at(-1) ?? "request"}: ${error.msg}`).join(" ");
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const response = await fetch(
    `/api${path}`,
    body === undefined
      ? { method }
      : { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
  );
  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(await response.json().catch(() => null)));
  }
  return response;
}

export async function getJson<T extends z.ZodType>(path: string, schema: T): Promise<z.output<T>> {
  return schema.parse(await (await send("GET", path)).json());
}

export async function sendJson<T extends z.ZodType>(
  method: "POST" | "PUT" | "DELETE",
  path: string,
  body: unknown,
  schema: T,
): Promise<z.output<T>> {
  return schema.parse(await (await send(method, path, body)).json());
}

/** For a request the server answers with 204 No Content. */
export async function sendEmpty(
  method: "POST" | "DELETE",
  path: string,
  body?: unknown,
): Promise<void> {
  await send(method, path, body);
}
