// The second login step: a code from an authenticator app. Only on a hosted server that has it switched on.
// The server checks it again with every request (backend/app/security/auth.py).

import { identity } from "./identity";

export const SECOND_FACTOR_REQUIRED = "SECOND_FACTOR_REQUIRED";

export interface Factor {
  id: string;
  name: string;
  since: string;
}

export interface NewFactor {
  id: string;
  /** The picture for the camera of the phone, as an address for <img>. */
  picture: string;
  /** The same key as text, for a phone without a camera. */
  key: string;
}

function checked<T>({ data, error }: { data: T | null; error: Error | null }): T {
  if (error) throw error;
  if (!data) throw new Error("The login service did not answer. Please try again.");
  return data;
}

const mfa = () => identity().auth.mfa;

/** The confirmed apps of this account. */
export async function loadFactors(): Promise<Factor[]> {
  const { totp } = checked(await mfa().listFactors());
  return totp.map(({ id, friendly_name, created_at }) => ({ id, name: friendly_name || "Authenticator app", since: created_at }));
}

/** Starts to add an app. An attempt that was never finished is replaced. */
export async function startFactor(): Promise<NewFactor> {
  const { all } = checked(await mfa().listFactors());
  for (const old of all) if (old.status === "unverified") checked(await mfa().unenroll({ factorId: old.id }));
  const name = `App added on ${new Date().toISOString().slice(0, 16).replace("T", " ")}`;
  const { id, totp } = checked(await mfa().enroll({ factorType: "totp", friendlyName: name, issuer: "Dual Lens" }));
  const drawing = totp.qr_code.slice(totp.qr_code.indexOf(",") + 1);
  return { id, picture: `data:image/svg+xml,${encodeURIComponent(drawing)}`, key: totp.secret };
}

/** From now on this login counts as confirmed with both steps. */
export async function confirmCode(factorId: string, code: string): Promise<void> {
  const answer = await mfa().challengeAndVerify({ factorId, code });
  if (answer.error?.code === "mfa_verification_failed") throw new Error("This code is wrong or too old. Type the newest code from the app.");
  checked(answer);
}

export async function removeFactor(factorId: string): Promise<void> {
  checked(await mfa().unenroll({ factorId }));
  await identity().auth.refreshSession(); // the old token would still say "both steps"
}
