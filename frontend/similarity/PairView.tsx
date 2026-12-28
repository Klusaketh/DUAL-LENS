"use client";

import { FileText } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Button, Card, Empty, Loading, PageHeader, Table, inputStyle } from "@/components/ui";
import { count } from "@/dashboard/stages";
import { api, LONG_TIMEOUT_MS } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, fileSize } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { codeNote, LEVEL_STATUS, LEVEL_TEXT, notCompared, percent, REVIEW_STATUS, REVIEW_TEXT, strength, textNote } from "@/lib/similarity";
import { Overlap } from "@/similarity/Overlap";
import { Limits } from "@/similarity/SimilarityPanel";
import type { PairDetails, SimilarityReviewStatus, SimilarPair, TextPlace } from "@/types/api";

/** Two projects side by side, with the places where they are equal. */
export function PairView({ hackathonId, firstId, secondId }: { hackathonId: string; firstId: string; secondId: string }) {
  const { user } = useAuth();
  const path = `/reports/hackathons/${hackathonId}/similarity/${firstId}/${secondId}`;
  const { data, failure, reload } = useApi<PairDetails>(path, undefined, LONG_TIMEOUT_MS);
  const back = { href: `/reports/similarity/${hackathonId}`, text: "Similar projects" };
  if (!data) return failure ? <ErrorState failure={failure} onRetry={reload} back={back} /> : <Loading lines={6} />;
  const { pair, passages, code, equal_files: files } = data;
  const nothing = passages.length + code.length + files.length === 0 && notCompared(pair).length < 4;

  return (
    <>
      <PageHeader breadcrumbs={[back]} title={`${pair.first.title} and ${pair.second.title}`}
        description={`${pair.first.team} and ${pair.second.team}. Passwords and keys are hidden here.`}
        actions={<Badge status={LEVEL_STATUS[pair.level]} text={`${LEVEL_TEXT[pair.level]} similarity`} />} />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <Card>
          <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-start">
            <Overlap percent={strength(pair)} look={pair.level} radius={38} />
            <Measures pair={pair} />
          </div>
        </Card>
        <ReviewCard key={pair.review?.reviewed_at ?? "new"} pair={pair} path={`${path}/review`} canChange={user?.role === "organizer"} onSaved={reload} />
      </div>
      {nothing && <Card><Empty icon={FileText} title="No equal passage, code or file">Only single words are the same, for example because both projects have the same topic.</Empty></Card>}
      {passages.length > 0 && (
        <Card title={count(passages.length, "equal passage")} description="Runs of at least 8 words that stand in both projects.">
          <ol className="space-y-5">
            {passages.map((passage, index) => (
              <li key={index}>
                <SideBySide pair={pair} first={passage.first} second={passage.second} note={`${passage.words} words`} />
              </li>
            ))}
          </ol>
        </Card>
      )}
      {code.length > 0 && (
        <Card title={count(code.length, "equal piece of code", "equal pieces of code")} description="Comments, imports, numbers and texts in quotes were ignored for the comparison.">
          <ol className="space-y-5">
            {code.map((piece, index) => (
              <li key={index}>
                <SideBySide code pair={pair} first={piece.first} second={piece.second}
                  note={piece.same_names ? "The same code" : "The same structure with other names"} />
              </li>
            ))}
          </ol>
        </Card>
      )}
      {files.length > 0 && (
        <Card flush title={count(files.length, "equal file")} description="The same content, byte by byte.">
          <Table head={[pair.first.title, pair.second.title, "Size"]}>
            {files.map((file) => (
              <tr key={file.first + file.second}>
                <td className="min-w-44 break-all">{file.first}</td>
                <td className="min-w-44 break-all">{file.second}</td>
                <td className="whitespace-nowrap tabular-nums text-soft">{fileSize(file.size_bytes)}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      <Limits sentences={data.limitations} />
    </>
  );
}

function Measures({ pair }: { pair: SimilarPair }) {
  const rows: [string, ReactNode][] = [];
  for (const [name, text] of [["Documents", pair.documents], ["Slides", pair.presentation], ["README", pair.readme]] as const) {
    if (text) rows.push([name, <Measure key={name} value={percent(text.same_words)} note={`the same words, ${textNote(text)}`} />]);
  }
  if (pair.code) {
    rows.push(["Code", (
      <Measure key="code" value={percent(Math.max(pair.code.of_first, pair.code.of_second))}
        note={`${codeNote(pair.code)}: ${percent(pair.code.of_first)} of ${pair.first.title}, ${percent(pair.code.of_second)} of ${pair.second.title}`} />
    )]);
  }
  if (pair.equal_documents) rows.push(["Uploaded documents", <Measure key="d" value={`${pair.equal_documents} equal`} note="exactly the same file" />]);
  if (pair.equal_files) rows.push(["Linked files", <Measure key="f" value={`${pair.equal_files} equal`} note="the same content, byte by byte" />]);
  const unknown = notCompared(pair);
  if (rows.length && unknown.length) rows.push(["Not compared", <span key="n" className="text-[0.8125rem] text-muted">{unknown.join(", ")}: one of the two projects has none that could be read</span>]);
  return (
    <dl className="w-full min-w-0 divide-y divide-line text-sm">
      {rows.length === 0 && <div className="py-2 text-muted">These two projects have nothing that can be compared. That does not mean 0%.</div>}
      {rows.map(([name, value]) => (
        <div key={name} className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-4 py-2.5 first:pt-0">
          <dt className="text-soft">{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Measure({ value, note }: { value: string; note: string }) {
  return (
    <>
      <span className="text-base font-semibold tabular-nums">{value}</span>
      <span className="ml-2 text-[0.8125rem] text-muted">{note}</span>
    </>
  );
}

function SideBySide({ pair, first, second, note, code = false }: {
  pair: SimilarPair;
  first: TextPlace;
  second: TextPlace;
  note: string;
  code?: boolean;
}) {
  return (
    <figure>
      <figcaption className="mb-2 text-[0.8125rem] font-medium">{note}</figcaption>
      <div className="grid overflow-hidden rounded-lg border border-line md:grid-cols-2 md:divide-x md:divide-line">
        {([[pair.first.title, first], [pair.second.title, second]] as const).map(([title, place], index) => (
          <div key={index} className={`min-w-0 ${index ? "border-t border-line md:border-t-0" : ""}`}>
            <p className="border-b border-line bg-canvas px-3.5 py-2 text-xs text-muted">
              <span className="font-medium text-ink">{title}</span> <span className="break-all">{place.file}</span>{place.place && `, ${place.place}`}
            </p>
            {code ? <Code place={place} /> : <p className="whitespace-pre-wrap break-words px-3.5 py-3 text-sm leading-relaxed text-soft">{place.text}</p>}
          </div>
        ))}
      </div>
    </figure>
  );
}

function Code({ place }: { place: TextPlace }) {
  const start = parseInt(place.place.replace(/\D*/, ""), 10) || 1;
  return (
    <div role="group" tabIndex={0} aria-label={`Code of ${place.file}`} className="max-h-96 overflow-auto py-2.5 font-mono text-xs leading-5">
      <table>
        <tbody>
          {place.text.split("\n").map((line, index) => (
            <tr key={index}>
              <td aria-hidden className="select-none px-3.5 text-right align-top tabular-nums text-muted">{start + index}</td>
              <td className="whitespace-pre pr-4 text-soft">{line || " "}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const CHOICES: SimilarityReviewStatus[] = ["open", "no_concern", "follow_up"];

function ReviewCard({ pair, path, canChange, onSaved }: { pair: SimilarPair; path: string; canChange: boolean; onSaved: () => Promise<void> }) {
  const { review } = pair;
  const [status, setStatus] = useState<SimilarityReviewStatus>(review?.status ?? "open");
  const [note, setNote] = useState(review?.note ?? "");
  const { busy, error, run } = useAction();

  function save(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await api.put(path, { status, note });
      await onSaved();
    });
  }

  const last = review && <p className="text-xs text-muted">{REVIEW_TEXT[review.status]}, by {review.reviewer} on {dateTime(review.reviewed_at)}.</p>;
  if (!canChange) {
    return (
      <Card title="What the organizer noted" actions={<Badge status={REVIEW_STATUS[review?.status ?? "open"]} text={REVIEW_TEXT[review?.status ?? "open"]} />}>
        {review?.note ? <p className="whitespace-pre-wrap break-words text-sm text-soft">{review.note}</p> : <p className="text-sm text-muted">No note yet.</p>}
        {last && <div className="mt-3">{last}</div>}
      </Card>
    );
  }
  return (
    <Card title="Your note" description="Talk to both teams before you conclude anything. The note changes no score.">
      <form method="post" onSubmit={save} className="space-y-4">
        <Alert>{error}</Alert>
        <fieldset>
          <legend className="sr-only">What did you find?</legend>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            {CHOICES.map((choice) => (
              <label key={choice} className="flex items-center gap-2 text-sm">
                <input type="radio" name="status" value={choice} checked={status === choice} onChange={() => setStatus(choice)} className="size-4 accent-[var(--color-action)]" />
                {REVIEW_TEXT[choice]}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="block text-sm font-medium">
          Note for the organizers
          <textarea className={inputStyle} rows={3} maxLength={1000} value={note} onChange={(event) => setNote(event.target.value)}
            placeholder="For example: both used the form of the college." />
        </label>
        <div className="flex flex-wrap items-center justify-between gap-3">
          {last ?? <span />}
          <Button type="submit" busy={busy}>Save note</Button>
        </div>
      </form>
    </Card>
  );
}
