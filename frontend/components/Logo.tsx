/** Two overlapping lenses. The shared part is the verified result. */
export function LogoMark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={className} fill="none">
      <rect width="32" height="32" rx="8" fill="#17191d" />
      <circle cx="12.5" cy="16" r="6.5" stroke="#6f8ff5" strokeWidth="2" />
      <circle cx="19.5" cy="16" r="6.5" stroke="#a596dd" strokeWidth="2" />
      <path d="M16 10.53a6.5 6.5 0 0 1 0 10.94 6.5 6.5 0 0 1 0-10.94Z" fill="#fff" />
    </svg>
  );
}

export function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`flex items-center gap-2.5 text-[0.9375rem] font-semibold tracking-tight text-ink ${className}`}>
      <LogoMark />
      Dual Lens
    </span>
  );
}
