/** The small editorial label of a section: number, rule, name. */
export function SectionIndex({ number, name, inverse = false }: { number: string; name: string; inverse?: boolean }) {
  return (
    <p className={`reveal flex items-center gap-3 font-mono text-[0.6875rem] uppercase tracking-[0.14em] ${inverse ? "text-white/60" : "text-muted"}`}>
      <span className={inverse ? "text-white" : "text-ink"}>{number}</span>
      <span aria-hidden className={`h-px w-8 ${inverse ? "bg-white/30" : "bg-line-strong"}`} />
      {name}
    </p>
  );
}
