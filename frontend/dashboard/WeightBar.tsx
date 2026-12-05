import { score } from "@/lib/format";

/** How much each criterion counts. The empty rest shows what is missing to 100. */
export function WeightBar({ criteria }: { criteria: { id: string; name: string; max_score: string }[] }) {
  const missing = Math.max(0, 100 - criteria.reduce((sum, item) => sum + Number(item.max_score || 0), 0));
  return (
    <div aria-hidden className="flex h-2 gap-0.5 overflow-hidden rounded-full">
      {criteria.filter((item) => Number(item.max_score) > 0).map((item, index) => (
        <div key={item.id} title={`${item.name}: ${score(item.max_score)}`} style={{ flexGrow: Number(item.max_score) }}
          className={`basis-0 transition-[flex-grow] duration-300 ${index % 2 ? "bg-brand-2" : "bg-brand"}`} />
      ))}
      {missing > 0 && <div style={{ flexGrow: missing }} className="basis-0 bg-subtle transition-[flex-grow] duration-300" />}
    </div>
  );
}
