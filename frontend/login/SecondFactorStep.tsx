"use client";

import { CodeForm, FactorSetup } from "@/components/SecondFactor";
import { Alert, Loading } from "@/components/ui";
import { useLoad } from "@/lib/hooks";
import { loadFactors } from "@/lib/secondFactor";

/** After the password: type a code, or connect an app when the account has none yet. */
export function SecondFactorStep() {
  const { data, error } = useLoad(loadFactors);
  const finish = () => window.location.replace("/login"); // starts again with the confirmed login and opens the own page

  if (error) return <Alert>{error}</Alert>;
  if (!data) return <Loading />;
  const [factor] = data;
  return (
    <>
      <h1 className="text-[1.75rem] font-semibold tracking-[-0.03em]">{factor ? "Enter your code" : "Protect your account"}</h1>
      <p className="mt-2 text-sm text-soft">
        {factor
          ? "Open the authenticator app on your phone and type the code for Dual Lens."
          : "Your role can change results or accounts, so a password alone is not enough. It takes about two minutes, once."}
      </p>
      <div className="mt-6">
        {factor ? <CodeForm factorId={factor.id} action="Continue" onDone={finish} /> : <FactorSetup onDone={finish} />}
      </div>
    </>
  );
}
