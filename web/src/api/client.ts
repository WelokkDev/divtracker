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

const errorBody = z.object({ detail: z.string() });

export async function getJson<T extends z.ZodType>(path: string, schema: T): Promise<z.output<T>> {
  const response = await fetch(`/api${path}`);
  if (!response.ok) {
    const body = errorBody.safeParse(await response.json().catch(() => null));
    throw new ApiError(
      response.status,
      body.success ? body.data.detail : "The server did not say what went wrong.",
    );
  }
  return schema.parse(await response.json());
}
