// The only place that talks to the backend. The frontend never calls an AI provider.

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
const TOKEN_KEY = "dual-lens-token";

/** A normal request gives up after this time. AI evaluations run in the background, so no request waits for a model. */
const TIMEOUT_MS = 30_000;
const UPLOAD_TIMEOUT_MS = 120_000;
/** For work on all projects of a hackathon at once: starting the evaluation, or comparing them. */
export const LONG_TIMEOUT_MS = 120_000;

/** Sent when the server says the login has ended. The open page stays, so nothing typed is lost. */
export const SESSION_EXPIRED = "dual-lens:session-expired";
/** Sent after logging in again on the same page. Pages load their data again. */
export const SESSION_RESTORED = "dual-lens:session-restored";

/** sessionStorage: every browser tab can be logged in with a different role. */
export const token = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (value: string) => sessionStorage.setItem(TOKEN_KEY, value),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  status: number;
  code: string;
  fields: { field: string; message: string }[];
  /** The server's reference for this request. It is also in the server log. */
  requestId: string | null;

  constructor(
    status: number,
    code: string,
    message: string,
    fields: { field: string; message: string }[] = [],
    requestId: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fields = fields;
    this.requestId = requestId;
  }
}

function networkError(): ApiError {
  return navigator.onLine
    ? new ApiError(0, "NETWORK", "The server cannot be reached. Is the backend running?")
    : new ApiError(0, "OFFLINE", "You are offline. Check your internet connection.");
}

const timeoutError = () => new ApiError(0, "TIMEOUT", "The server did not answer in time. Please try again.");

async function send(
  method: string, path: string, body?: unknown, idempotencyKey?: string, revision?: string, timeout = TIMEOUT_MS,
): Promise<Response> {
  const headers: Record<string, string> = {};
  const currentToken = token.get();
  if (currentToken) headers.Authorization = `Bearer ${currentToken}`;
  if (revision) headers["If-Match"] = revision;
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(API_URL + path, {
      method,
      headers,
      cache: "no-store",
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(timeout),
    });
  } catch (problem) {
    throw problem instanceof DOMException && problem.name === "TimeoutError" ? timeoutError() : networkError();
  }
  if (response.ok) return response;
  throw errorFrom(response.status, await response.json().catch(() => null));
}

interface ErrorBody {
  error?: { code?: string; message?: string; request_id?: string; details?: { fields?: ApiError["fields"] } };
}

function errorFrom(status: number, body: ErrorBody | null): ApiError {
  if (status === 401 && token.get()) {
    // Not a page change: the session dialog asks for the password and the page keeps its state.
    token.clear();
    window.dispatchEvent(new Event(SESSION_EXPIRED));
  }
  const error = body?.error;
  return new ApiError(
    status,
    error?.code ?? "UNKNOWN",
    error?.message ?? "Something went wrong.",
    error?.details?.fields ?? [],
    error?.request_id ?? null,
  );
}

/** fetch() cannot report how much is already sent, so uploads use XMLHttpRequest. */
function sendFile<T>(
  path: string, file: File, onProgress: (percent: number) => void, fields: Record<string, string> = {},
): Promise<T> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", API_URL + path);
    request.setRequestHeader("Authorization", `Bearer ${token.get()}`);
    request.responseType = "json";
    request.timeout = UPLOAD_TIMEOUT_MS;
    request.upload.onprogress = (event) => onProgress(Math.round((event.loaded / event.total) * 100));
    request.onload = () =>
      request.status < 300 ? resolve(request.response as T) : reject(errorFrom(request.status, request.response));
    request.onerror = () => reject(networkError());
    request.ontimeout = () => reject(timeoutError());
    const form = new FormData();
    form.append("file", file);
    for (const [name, value] of Object.entries(fields)) form.append(name, value);
    request.send(form);
  });
}

async function json<T>(response: Promise<Response>): Promise<T> {
  const result = await response;
  return (result.status === 204 ? undefined : await result.json()) as T;
}

export const api = {
  get: <T>(path: string, timeout?: number) => json<T>(send("GET", path, undefined, undefined, undefined, timeout)),
  /** Pass an idempotency key for actions that must never happen twice. */
  post: <T>(path: string, body?: unknown, idempotencyKey?: string, timeout?: number) =>
    json<T>(send("POST", path, body, idempotencyKey, undefined, timeout)),
  patch: <T>(path: string, body: unknown, revision?: string) => json<T>(send("PATCH", path, body, undefined, revision)),
  put: <T>(path: string, body: unknown) => json<T>(send("PUT", path, body)),
  delete: (path: string) => json<void>(send("DELETE", path)),

  upload: sendFile,

  /** Downloads need the login header, so a plain link would not work. */
  download: async (path: string, filename: string, timeout?: number) => {
    const url = URL.createObjectURL(await (await send("GET", path, undefined, undefined, undefined, timeout)).blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  },
};
