"use client";

import { Card, Alert, Loading } from "@/components/ui";
import { useApi } from "@/lib/hooks";

interface Evidence {
  demo: boolean | null;
  sources: {path:string; text:string}[];
  slides: {file:string; slide:number; excerpt:string; keywords:string[]}[];
}

export function SourceReview({ id }: {id:string}) {
  const {data,error} = useApi<Evidence>("/submissions/"+id+"/evidence");
  if (!data) return error ? <Alert>{error}</Alert> : <Loading />;
  return <Card title="Slide and source review" description="Shared words can help locate evidence. Verify each claim yourself.">
    {data.demo !== null && <Alert look={data.demo ? "info" : "warning"}>
      {data.demo ? "Demo server responded. Functionality is unverified." : "Demo reachability unconfirmed."}
    </Alert>}
    <p className="my-3 text-sm text-muted">{data.slides.length} slides · {data.sources.length} captured source files</p>
    {data.slides.map((s,i) => <details key={i} className="border-t border-line py-3 text-sm">
      <summary className="cursor-pointer">{s.file} · Slide {s.slide}</summary>
      <p className="my-2 whitespace-pre-wrap break-words">{s.excerpt}</p>
      <p className="text-muted">{s.keywords.length ? "Also in source · "+s.keywords.join(", ") : "No shared keywords found"}</p>
    </details>)}
    {data.sources.map((s,i) => <details key={i} className="border-t border-line py-3 text-sm">
      <summary className="cursor-pointer break-all">{s.path}</summary>
      <pre className="mt-3 max-h-80 overflow-auto rounded bg-canvas p-3 text-xs">{s.text.split("\n").map((line,n) => (n+1)+"  "+line).join("\n")}</pre>
    </details>)}
  </Card>;
}
