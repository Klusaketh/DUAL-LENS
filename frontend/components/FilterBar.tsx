import { Search } from "lucide-react";
import type { ReactNode } from "react";
import { fieldBase } from "@/components/ui";

/** A search field and optional selects above a list. Filters only what is already loaded. */
export function FilterBar({ search, onSearch, placeholder, children }: {
  search: string;
  onSearch: (text: string) => void;
  placeholder: string;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3 px-5 pb-4">
      <label className="relative min-w-0 flex-1 basis-56 sm:max-w-xs">
        <span className="sr-only">{placeholder}</span>
        <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
        <input type="search" data-page-search value={search} onChange={(event) => onSearch(event.target.value)} placeholder={placeholder}
          className={`${fieldBase} h-9 w-full pl-9 pr-3`} />
      </label>
      {children}
    </div>
  );
}

export function FilterSelect({ label, value, onChange, options }: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; text: string }[];
}) {
  return (
    <label className="min-w-0 basis-44 max-sm:grow">
      <span className="sr-only">{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)} className={`${fieldBase} h-9 w-full px-3`}>
        {options.map((option) => <option key={option.value} value={option.value}>{option.text}</option>)}
      </select>
    </label>
  );
}

/** Case-insensitive search in a few texts. */
export const matches = (search: string, ...texts: string[]) =>
  texts.some((text) => text.toLowerCase().includes(search.trim().toLowerCase()));
