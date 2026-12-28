"use client";

import { useState } from "react";
import type { ReactNode } from "react";
import { ArrowRight, Check, CirclePlay, Scale, UsersRound } from "lucide-react";
import { Lenses } from "./Lenses";

// Fixed teaching examples only. The backend owns every real evaluation.
const examples = [
  { label: "5-mark gap", a: "80", b: "85", result: "82.5", reason: "Both scores are valid. A gap of exactly 5 qualifies." },
  { label: "7-mark gap", a: "78", b: "85", result: null, reason: "The scores differ by more than 5 marks." },
  { label: "Missing score", a: "84", b: "—", result: null, reason: "Evaluator B timed out. Both scores are required." },
];

export function Stage({ primary, workflow }: { primary?: ReactNode; workflow: string }) {
  const [selected, select] = useState(0);
  const item = examples[selected];
  return (
    <section className="dl-stage" aria-labelledby="dl-headline">
      <div className="dl-wrap dl-stage-body">
        <div className="dl-message">
          <p className="dl-kicker">Hackathon evaluation</p>
          <h1 id="dl-headline">Two perspectives.<br /><span>One decision.</span></h1>
          <p className="dl-lede">Two AI evaluators score each project independently against the same rubric. A judge reviews missing evidence, invalid results and gaps over five marks.</p>
          <div className="dl-actions">
            {primary ?? <a className="dl-button" href="#projects">Explore projects <ArrowRight size={19}/></a>}
            <a className="dl-secondary" href={workflow}><CirclePlay size={19}/>How it works</a>
          </div>
        </div>
        <div className="dl-visual">
          <Lenses a={item.a} b={item.b} />
          <div className="dl-result" aria-live="polite" aria-atomic="true">
            {item.result ?
              <div className="dl-outcome"><span><Check size={17} strokeWidth={3}/></span>Auto-finalized <strong>{item.result}<small> / 100</small></strong></div> :
              <div className="dl-outcome dl-manual"><span><Scale size={17}/></span>Human review required</div>}
            <p>{item.reason}</p>
          </div>
        </div>
      </div>
      <div className="dl-wrap dl-stage-foot">
        <span className="dl-team"><UsersRound size={17}/>Team Deep Spark</span>
        <div className="dl-options" role="group" aria-label="Example scores">
          <span>Try an example</span>
          {examples.map((ex,i) => <button type="button" key={ex.label} aria-pressed={i === selected} onClick={() => select(i)}>{ex.label}</button>)}
        </div>
      </div>
    </section>
  );
}
