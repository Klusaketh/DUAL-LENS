import Link from "next/link";
import { Brand } from "@/components/Logo";
import { Lenses } from "@/presentation/Lenses";

/** Desktop sign-in panel. The numbers are an example, independent of the login. */
export function BrandPanel() {
  return (
    <aside className="dl-signin hidden lg:flex">
      <Link href="/" aria-label="Dual Lens and Calibo AI Academy home"><Brand /></Link>
      <div className="dl-login-example">
        <Lenses a="80" b="85" />
        <p>Example score <strong>82.5 / 100</strong></p>
      </div>
      <div>
        <h2>Two perspectives.<br/>One decision.</h2>
        <p>Two evaluators work independently. A judge reviews missing evidence, invalid results and score gaps over five marks.</p>
      </div>
    </aside>
  );
}
