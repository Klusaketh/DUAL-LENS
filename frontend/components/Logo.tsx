import { PartnerLogo } from "./PartnerLogo";

/** The lenses overlap where the two readings agree. */
export function LogoMark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 44 34" aria-hidden="true" className={className} fill="none">
      <circle cx="15.5" cy="17" r="12.7" stroke="#126af7" strokeWidth="5" />
      <circle cx="28.5" cy="17" r="12.7" stroke="#7241ea" strokeWidth="5" />
      <path d="M22 6.1a12.7 12.7 0 0 1 0 21.8" stroke="#19b8dc" strokeWidth="5" />
    </svg>
  );
}

export function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`flex items-center gap-2.5 text-[0.9375rem] font-semibold tracking-tight ${className}`}>
      <LogoMark />
      Dual Lens
    </span>
  );
}

/** The Academy lockup is for the website and workspace. Certificates use Logo alone. */
export function Brand({ compact = false, logoSrc }: { compact?: boolean; logoSrc?: string }) {
  return (
    <span className={compact ? "dl-brand dl-compact" : "dl-brand"}>
      <LogoMark className="dl-mark"/>
      <span>Dual Lens</span>
      <span className="dl-divider" aria-hidden="true" />
      <PartnerLogo src={logoSrc} />
    </span>
  );
}
