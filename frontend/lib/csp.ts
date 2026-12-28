/**
 * The Content Security Policy: what a page of this website may load and where it may send data.
 *
 * The login token is in the browser storage. A script that somebody manages to put into a page could read it,
 * so only scripts with the secret number (nonce) of this one page view may run, and data can only go to our API
 * and to the login service.
 */
export interface PolicyOptions {
  development: boolean;
  /** Addresses of the API and of the login service. Empty values are ignored. */
  servers: (string | undefined)[];
}

const origin = (address: string) => new URL(address).origin;

export function contentSecurityPolicy(nonce: string, { development, servers }: PolicyOptions): string {
  const targets = [...new Set(servers.filter((address): address is string => Boolean(address)).map(origin))];
  const onlyHttps = targets.length > 0 && targets.every((address) => address.startsWith("https://"));
  const rules: Record<string, string[]> = {
    "default-src": ["'self'"],
    // React needs eval only for its error messages during development.
    "script-src": ["'self'", `'nonce-${nonce}'`, "'strict-dynamic'", ...(development ? ["'unsafe-eval'"] : [])],
    "style-src": ["'self'", development ? "'unsafe-inline'" : `'nonce-${nonce}'`],
    // The width of a score bar is a style attribute. It can change how something looks, but it cannot run code.
    "style-src-attr": ["'unsafe-inline'"],
    "img-src": ["'self'", "blob:", "data:"],
    "font-src": ["'self'"],
    "connect-src": ["'self'", ...targets, ...(development ? ["ws:"] : [])],
    "object-src": ["'none'"],
    "frame-src": ["'none'"],
    "base-uri": ["'self'"],
    "form-action": ["'self'"],
    "frame-ancestors": ["'none'"],
    ...(onlyHttps ? { "upgrade-insecure-requests": [] } : {}),
  };
  return Object.entries(rules).map(([name, values]) => [name, ...values].join(" ")).join("; ");
}
