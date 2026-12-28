"use client";

import { FileCode2, Presentation, SearchX } from "lucide-react";
import { useState } from "react";
import { Alert, Card, Empty, Loading } from "@/components/ui";
import { count } from "@/dashboard/stages";
import { useApi } from "@/lib/hooks";

const finding = {
  no_code: "No code in the selected evidence",
  no_match: "No matching words",
  too_short: "Too little text to compare",
  one_word: "One matching word",
  related: "Multiple matching words",
};
type Excerpt = { source: string; quote: string };
interface Evidence {
  claims: {document: Excerpt; state: keyof typeof finding; code: Excerpt | null; line: number | null}[];
  demo: boolean | null;
  sources: { path: string; text: string }[];
  slides: { file: string; slide: number; excerpt: string; keywords: string[] }[];
}

/** The slides and the code of the project side by side with their list. Names of the team are hidden. */
export function SourceReview({ id }: { id: string }) {
  const { data, error } = useApi<Evidence>(`/submissions/${id}/evidence`);
  const [selected, select] = useState("");
  if (!data) return error ? <Alert>{error}</Alert> : <Loading />;
  const { slides, sources, demo } = data;
  const keys = [...slides.map((_, index) => `slide-${index}`), ...sources.map((_, index) => `code-${index}`)];
  const current = keys.includes(selected) ? selected : keys[0];
  const slide = slides[keys.indexOf(current)];
  const source = sources[keys.indexOf(current) - slides.length];

  const entry = (key: string, name: string, Icon: typeof FileCode2, folder?: string) => {
    return (
      <li key={key}>
        <button type="button" aria-current={key === current} onClick={() => select(key)}
          className={`flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-[0.8125rem] transition-colors ${key === current ? "bg-subtle font-medium text-ink" : "text-soft hover:bg-subtle/60"}`}>
          <Icon aria-hidden className="size-4 shrink-0 text-muted" />
          <span className="min-w-0">
            <span className="block truncate">{name}</span>
            {folder && <span className="block truncate text-xs font-normal text-muted" title={folder}>{folder}</span>}
          </span>
        </button>
      </li>
    );
  };

  return (
    <Card flush title="Slides and code"
      description={`${count(slides.length, "slide")} and ${count(sources.length, "code file")} were read. ${demo === null ? "" : demo ? "The demo link answered, but nobody has checked what it does." : "The demo link did not answer."}`}>
      {data.claims?.length > 0 && <details className="border-t border-line text-sm">
        <summary className="cursor-pointer px-5 py-4 font-semibold">Claim review · {data.claims.length} candidate excerpts</summary>
        <p className="px-5 pb-4 text-soft">Local demo · These are document excerpts from the frozen package. Each possible match needs human confirmation. Matching words alone cannot verify a feature.</p>
        <ol className="max-h-96 divide-y divide-line overflow-y-auto">
          {data.claims.map(({document, state, code, line}, i) => <li key={i}
            className="grid gap-4 bg-canvas px-5 py-4 [overflow-wrap:anywhere] sm:grid-cols-2">
            <div>
              <p className="text-xs font-medium text-muted">{document.source}</p>
              <blockquote className="mt-2 leading-relaxed">{document.quote}</blockquote>
            </div>
            <div className="min-w-0">
              <p className="font-medium text-soft">{finding[state]}</p>
              {code && <>
                <p className="mt-1 text-xs text-muted">{code.source} · line {line}</p>
                <code className="mt-2 block whitespace-pre-wrap rounded-md border border-line bg-surface p-2 text-xs">{code.quote}</code>
              </>}
            </div>
          </li>)}
        </ol>
      </details>}
      {keys.length === 0 ? (
        <Empty icon={SearchX} title="No slides and no code">The team uploaded no slides, and no GitHub code was read before the evaluation.</Empty>
      ) : (
        <div className="grid border-t border-line md:grid-cols-[15rem_minmax(0,1fr)]">
          <ul aria-label="Slides and files" className="max-h-56 space-y-0.5 overflow-y-auto border-b border-line p-2 md:max-h-[30rem] md:border-b-0 md:border-r">
            {slides.map((item, index) => entry(`slide-${index}`, `Slide ${item.slide}`, Presentation))}
            {sources.map((item, index) => entry(`code-${index}`, item.path.split("/").at(-1)!, FileCode2, item.path.split("/").slice(0, -1).join("/")))}
          </ul>
          {slide && (
            <div className="max-h-[30rem] overflow-y-auto p-5 text-sm">
              <h3 className="font-semibold">Slide {slide.slide} <span className="font-normal text-muted">of {slide.file}</span></h3>
              <p className="mt-3 max-w-2xl whitespace-pre-wrap break-words leading-relaxed text-soft">{slide.excerpt}</p>
              <p className="mt-5 border-t border-line pt-4 text-[0.8125rem] text-muted">
                {slide.keywords.length
                  ? <>These words also appear in the code: <span className="text-soft">{slide.keywords.join(", ")}</span>. That can help you find the place, but it proves nothing.</>
                  : "None of its words appear in the code that was read."}
              </p>
            </div>
          )}
          {source && (
            <pre tabIndex={0} aria-label={source.path} className="max-h-[30rem] overflow-auto py-3 font-mono text-xs leading-5">
              {source.text.split("\n").map((line, index) => (
                <span key={index} className="flex">
                  <span aria-hidden className="sticky left-0 w-12 shrink-0 select-none bg-surface pr-3 text-right text-muted">{index + 1}</span>
                  <code className="pr-5">{line || " "}</code>
                </span>
              ))}
            </pre>
          )}
        </div>
      )}
    </Card>
  );
}
