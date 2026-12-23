"use client";

import { useParams } from "next/navigation";
import { BadgeCheck } from "lucide-react";
import { Alert, Button, Loading } from "@/components/ui";
import { useApi } from "@/lib/hooks";

interface RecordData {
  recipient: string;
  event: string;
  organization: string | null;
  issued: string;
}

export default function CertificatePage() {
  const { id } = useParams<{id:string}>();
  const valid = /^[0-9a-f-]{36}$/i.test(id);
  const {data,error} = useApi<RecordData>(valid ? "/reports/certificates/"+id : null);
  if (!valid || error) return <Alert>{error || "Invalid certificate link."}</Alert>;
  if (!data) return <Loading />;
  return <div className="grid min-h-dvh place-items-center bg-slate-100 p-4 print:min-h-0 print:bg-white">
    <div className="w-full max-w-4xl text-center">
      <article className="border-8 border-double border-teal-800 bg-white px-5 py-14 text-slate-900 sm:px-14">
        <BadgeCheck className="mx-auto size-12 text-teal-700" aria-hidden />
        <p className="mt-3 text-xs font-semibold uppercase tracking-widest text-teal-800">Verified participation · Dual Lens</p>
        {data.organization && <p className="mt-6 break-words font-semibold">{data.organization}</p>}
        <h1 className="mt-5 font-serif text-3xl sm:text-5xl">Certificate of participation</h1>
        <p className="mt-10 text-slate-600">Presented to</p>
        <p className="my-4 break-words font-serif text-4xl italic text-teal-800">{data.recipient}</p>
        <p>for participating in</p>
        <p className="mt-3 break-words text-xl font-semibold">{data.event}</p>
        <footer className="mt-12 border-t border-slate-200 pt-5 text-xs text-slate-600">
          Issued {new Date(data.issued).toISOString().slice(0,10)} UTC
          <p className="mt-2 break-all">Verify at {location.origin}/certificates/{id}</p>
        </footer>
      </article>
      <div className="mt-5 print:hidden"><Button onClick={() => window.print()}>Print or save PDF</Button></div>
    </div>
  </div>;
}
