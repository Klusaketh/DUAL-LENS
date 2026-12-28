"use client";

import { Link2, Printer } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { renderSVG } from "uqr";
import { Logo, LogoMark } from "@/components/Logo";
import { Rings } from "@/components/Rings";
import { Alert, Button, Loading } from "@/components/ui";
import { useApi } from "@/lib/hooks";

interface Certificate {
  recipient: string;
  event: string;
  organization: string | null;
  issued: string;
}

/** Public: everyone with the random link can check a certificate. It is also the page that is printed. */
export default function CertificatePage() {
  const { id } = useParams<{ id: string }>();
  const valid = /^[0-9a-f-]{36}$/i.test(id);
  const { data, error } = useApi<Certificate>(valid ? `/reports/certificates/${id}` : null);
  const [copied, setCopied] = useState(false);

  if (!valid || error) {
    return (
      <main className="mx-auto max-w-md px-5 py-24">
        <Logo />
        <h1 className="mt-10 text-2xl font-semibold tracking-tight">This certificate cannot be confirmed</h1>
        <div className="mt-4"><Alert>{error ?? "The link is not complete. Copy it again from the certificate."}</Alert></div>
      </main>
    );
  }
  if (!data) return <div className="mx-auto max-w-4xl p-6"><Loading /></div>;

  const address = `${location.origin}/certificates/${id}`;
  const issued = new Date(data.issued).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  return (
    <div className="min-h-dvh bg-canvas print:min-h-0 print:bg-white">
      <header className="mx-auto flex max-w-[70rem] flex-wrap items-center justify-between gap-3 px-5 py-4 print:hidden">
        <Link href="/" aria-label="Dual Lens website"><Logo /></Link>
        <div className="flex gap-2">
          <Button look="secondary" onClick={async () => { await navigator.clipboard.writeText(address); setCopied(true); }}>
            <Link2 aria-hidden className="size-4" /> {copied ? "Link copied" : "Copy link"}
          </Button>
          <Button onClick={() => window.print()}><Printer aria-hidden className="size-4" /> Print or save as PDF</Button>
        </div>
      </header>
      <main className="px-4 pb-10 print:p-0">
        <article className="certificate relative mx-auto flex w-full max-w-[70rem] flex-col overflow-hidden bg-white text-ink shadow-popover sm:aspect-[297/210] print:h-[210mm] print:w-[297mm] print:max-w-none print:shadow-none">
          <Rings distance={96} count={40} gap={6.5} strokeWidth={0.8}
            className="absolute -right-[17%] top-1/2 w-[60%] -translate-y-1/2 opacity-55 max-sm:hidden print:block" />
          <div className="relative flex flex-1 flex-col justify-between gap-12 p-7 sm:p-[6.5%]">
            <header className="flex items-center gap-4">
              <LogoMark className="size-10 sm:size-12" />
              {data.organization && <p className="break-words text-lg font-semibold tracking-tight">{data.organization}</p>}
            </header>
            <div className="sm:max-w-[68%]">
              <h1 className="text-[clamp(1.125rem,1.9vw,1.375rem)] text-soft">Certificate of participation</h1>
              <p className="mt-4 break-words text-[clamp(2.25rem,5.4vw,4.25rem)] font-semibold leading-[1.02] tracking-[-0.045em]">{data.recipient}</p>
              <p className="mt-5 text-[clamp(1rem,1.9vw,1.375rem)] leading-relaxed text-soft">took part in <span className="font-semibold text-ink">{data.event}</span>.</p>
            </div>
            <footer className="flex items-end gap-5">
              <span className="size-20 shrink-0 sm:size-24 [&_svg]:size-full" role="img" aria-label="QR code with the link of this certificate"
                dangerouslySetInnerHTML={{ __html: renderSVG(address, { border: 0 }) }} />
              <div className="min-w-0 rounded bg-white/85 pr-2 text-xs leading-relaxed text-soft sm:text-[0.8125rem]">
                <p className="font-medium text-ink">Issued on {issued}</p>
                <p>Scan the code to check this certificate. It confirms participation, not a rank.</p>
                <p className="break-all">{address}</p>
              </div>
            </footer>
          </div>
        </article>
      </main>
    </div>
  );
}
