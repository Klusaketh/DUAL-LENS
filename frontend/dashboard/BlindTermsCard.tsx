"use client";

import { EyeOff } from "lucide-react";
import { useState } from "react";
import { Alert, Button, Card, Field, inputStyle } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import type { Hackathon } from "@/types/api";

const EDITABLE = ["draft", "open", "closed"];

/** Blind evaluation: what is hidden from the AI models, and what judges see. */
export function BlindTermsCard({ hackathon, onChange }: { hackathon: Hackathon; onChange: () => Promise<void> }) {
  const [text, setText] = useState(hackathon.blind_terms.join("\n"));
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();
  const editable = EDITABLE.includes(hackathon.status);

  const save = () =>
    run(async () => {
      const blind_terms = text.split("\n").map((line) => line.trim()).filter(Boolean);
      await api.patch(`/hackathons/${hackathon.id}`, { blind_terms });
      await onChange();
      setSaved(true);
    });

  return (
    <Card
      title={<span className="flex items-center gap-2"><EyeOff aria-hidden className="size-4 text-muted" /> Blind evaluation</span>}
      description="Before any text reaches an AI model, the names, e-mail addresses and roll numbers of team members and the team name are replaced with placeholders such as [MEMBER_1] and [TEAM]. Judges see a code such as DL-07 instead of the team."
    >
      <div className="space-y-3">
        <Field label="Institution names to hide as well" hint="One per line, at least 3 characters. Names we do not know cannot be hidden.">
          <textarea className={`${inputStyle} min-h-24`} value={text} disabled={!editable}
            onChange={(event) => { setText(event.target.value); setSaved(false); }}
            placeholder={"KL University\nKoneru Lakshmaiah Education Foundation"} />
        </Field>
        <Alert>{error}</Alert>
        {saved && !error && <Alert look="success">Saved. New evaluations use this list.</Alert>}
        {editable
          ? <Button look="secondary" busy={busy} onClick={save}>Save list</Button>
          : <p className="text-xs text-muted">Fixed once evaluation has started.</p>}
      </div>
    </Card>
  );
}
