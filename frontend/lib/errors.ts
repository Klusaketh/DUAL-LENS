// Turns any error into a message a person can act on. Pure functions, except logError.

import { ApiError } from "./api.ts";

export type ProblemKind =
  | "offline" | "unreachable" | "timeout" | "session" | "forbidden" | "not_found"
  | "conflict" | "rate_limited" | "invalid" | "server" | "unknown";

export interface Problem {
  kind: ProblemKind;
  title: string;
  message: string;
  /** True when sending the same request again can help. */
  retry: boolean;
  /** The server's reference, so a developer can find the request in the server log. */
  reference: string | null;
}

function fromApi(error: ApiError): Omit<Problem, "reference"> {
  const message = error.message;
  if (error.code === "OFFLINE") return { kind: "offline", title: "You are offline", message: "The page loads again by itself when the connection is back.", retry: true };
  if (error.code === "TIMEOUT") return { kind: "timeout", title: "The server took too long", message, retry: true };
  if (error.status === 0) return { kind: "unreachable", title: "The server cannot be reached", message: "The Dual Lens server is not answering. It may be restarting. Try again in a moment.", retry: true };
  if (error.status === 401) return { kind: "session", title: "Your session has ended", message: "Log in again to continue.", retry: false };
  if (error.status === 403) return { kind: "forbidden", title: "You do not have permission", message, retry: false };
  if (error.status === 404) return { kind: "not_found", title: "Not found", message: `${message} It may not exist, or your account cannot open it.`, retry: false };
  if (error.status === 409) return { kind: "conflict", title: "This has changed in the meantime", message, retry: false };
  if (error.status === 429) return { kind: "rate_limited", title: "Too many requests", message, retry: true };
  if (error.status >= 500) return { kind: "server", title: "Something went wrong on the server", message: "The error was logged on the server. Your saved data is not affected. Try again in a moment.", retry: true };
  return { kind: "invalid", title: "The request was not accepted", message, retry: false };
}

export function describeProblem(error: unknown): Problem {
  if (error instanceof ApiError) return { ...fromApi(error), reference: error.requestId };
  const message = error instanceof Error && error.message ? error.message : "An unexpected error happened.";
  return { kind: "unknown", title: "Something went wrong", message, retry: true, reference: null };
}

const WORTH_LOGGING: ProblemKind[] = ["unreachable", "timeout", "server", "unknown"];

/**
 * Writes errors that point to a bug or an outage to the browser console, with the server's
 * request reference. Expected answers (wrong input, no permission) are not logged.
 */
export function logError(where: string, error: unknown): void {
  const problem = describeProblem(error);
  if (!WORTH_LOGGING.includes(problem.kind)) return;
  console.error(`[Dual Lens] ${where}: ${problem.title}`, {
    kind: problem.kind,
    reference: problem.reference,
    error,
  });
}
