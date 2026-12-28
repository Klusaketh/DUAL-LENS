"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/Logo";
import { Alert, Loading } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import type { PrivacyNotice } from "@/types/api";

/**
 * The public privacy notice. The institution, its contact and the retention time come from the server.
 * When the meaning of this text changes, also change NOTICE_VERSION in backend/app/services/privacy_service.py:
 * teams then have to accept the new version.
 */
export function PrivacyNoticePage() {
  const { data, error } = useApi<PrivacyNotice>("/privacy");
  return (
    <div className="min-h-dvh bg-surface">
      <header className="border-b border-line">
        <div className="mx-auto flex h-16 max-w-[46rem] items-center justify-between px-5 sm:px-8">
          <Link href="/" aria-label="Dual Lens website"><Logo /></Link>
          <Link href="/login" className="text-sm font-medium underline-offset-4 hover:underline">Log in</Link>
        </div>
      </header>
      <main className="mx-auto max-w-[46rem] px-5 pb-24 pt-14 sm:px-8">
        <h1 className="text-[2.5rem] font-semibold leading-tight tracking-[-0.04em]">Privacy notice</h1>
        {!data ? <div className="mt-8">{error ? <Alert>{error}</Alert> : <Loading lines={5} />}</div> : <Notice notice={data} />}
      </main>
    </div>
  );
}

function Notice({ notice }: { notice: PrivacyNotice }) {
  const { institution, contact, retention_days: days, version } = notice;
  return (
    <>
      <p className="mt-3 text-sm text-muted">Version {version}</p>
      {(!institution || !contact) && (
        <div className="mt-6">
          <Alert look="warning">This notice is not complete. The operator of this server still has to add {[!institution && "the name of the institution", !contact && "a contact address"].filter(Boolean).join(" and ")}.</Alert>
        </div>
      )}
      <div className="mt-10 space-y-10 leading-relaxed text-soft">
        <Part title="Who is responsible">
          <p>{institution ?? "The institution that runs this hackathon"} runs Dual Lens for its hackathons. Questions and requests: {contact ? <span className="font-medium text-ink">{contact}</span> : "ask the organizer of your hackathon"}.</p>
        </Part>
        <Part title="What we store">
          <ul className="list-disc space-y-1.5 pl-5">
            <li>Your name and email address. For students also the institution, department, roll number and year of study.</li>
            <li>Your team, your project, your documents and the text inside them.</li>
            <li>Code from the public GitHub repository that your team links. We read it once and never run it.</li>
            <li>Scores, reasons and decisions, and a log of who did what and when. It also contains logins, downloads of documents and refused access.</li>
          </ul>
        </Part>
        <Part title="Why we store it">
          <p>
            To run the hackathon, to score every project by the same rubric, and to be able to explain and check each score later.
            The organizer can also compare the documents and the code of all projects of your hackathon with each other, to find copies. This happens on our server, a person looks at every match, and it changes no score by itself.
            We do not use your data for advertising and we do not sell it.
          </p>
        </Part>
        <Part title="What the AI evaluators receive">
          <p>
            After the deadline, the text of your documents, your project description and the code we read are sent to OpenAI (USA) and Anthropic (USA). Both score the project on their own.
            Before sending, we replace the names and roll numbers of your team, the names of your team and institution, email addresses and phone numbers with placeholders.
            We also remove passwords and keys that we recognize. No program finds everything, and other names in your documents can remain.
            Please do not put passwords or private information about other people into them.
          </p>
        </Part>
        <Part title="How the result is decided">
          <p>
            Two AI evaluators suggest scores. If both are valid and at most 5 marks apart, a fixed rule uses their mean. In every other case a judge decides.
            After the release, your team can send one appeal, and a person answers it.
          </p>
        </Part>
        <Part title="Who can see it">
          <p>Your team, the organizer of your hackathon and the admins of this server. Judges see your project with an anonymous code instead of names. Everyone who has the link of a certificate can see the name, the event and the date on it.</p>
        </Part>
        <Part title="How long we keep it">
          <p>
            {days
              ? `Documents, their text and the code we read are deleted ${days} days after the results are released.`
              : "Documents are kept until the operator of this server deletes them."}{" "}
            Notes about similar projects are deleted at the same time. Scores, decisions and the log stay, because they are the record of the result. They can contain short quotes from your documents.
          </p>
        </Part>
        <Part title="What you can do">
          <ul className="list-disc space-y-1.5 pl-5">
            <li>Download your account, teams, projects, agreements and certificates as one file, in Settings.</li>
            <li>Correct your name, in Settings.</li>
            <li>Take your project back until the deadline: reopen it, and do not hand it in again.</li>
            <li>Delete your account, in Settings, after the results of your hackathons are released.</li>
            <li>Ask for anything else through the contact above, also after the evaluation has started.</li>
          </ul>
        </Part>
        <Part title="If you are under 18">
          <p>Ask a parent or guardian to read this notice and to agree before your team hands in a project.</p>
        </Part>
      </div>
    </>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return <section><h2 className="mb-2.5 text-lg font-semibold tracking-tight text-ink">{title}</h2>{children}</section>;
}
