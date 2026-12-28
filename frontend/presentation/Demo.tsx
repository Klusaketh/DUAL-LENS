"use client";

import { ArrowLeft, ArrowRight, BadgeCheck, CheckCircle2, ChevronRight, CircuitBoard, ClipboardCheck, FileText, Folders, GraduationCap, HeartPulse, Leaf, Maximize, Minimize, Scale, Search, ShieldCheck, Waves, X, Zap } from "lucide-react";
import { useEffect, useState } from "react";
import { Brand } from "../components/Logo";
import { Stage } from "./Stage";
import projects from "./projects.json";

// These read-only examples mirror the local demo fixtures. There are no requests or writes here.
const icons = [Zap, HeartPulse, Leaf, GraduationCap, Waves, Search];
const rubric = [
  ["Innovation",20], ["Technical implementation",25], ["Problem relevance",20],
  ["Usability",15], ["Presentation",10], ["Impact",10],
] as const;
const nav = [["overview","Overview"],["workflow","How it works"],["projects","Projects"]];
const steps = [
  {icon:FileText, name:"Prepare the evidence", text:"The platform extracts text from files and code, removes sensitive details and records which sources it used."},
  {icon:CircuitBoard, name:"Score independently", text:"Both evaluators receive the same frozen evidence and rubric. Neither sees the other’s answer."},
  {icon:ShieldCheck, name:"Check the scores", text:"The server checks the evidence and adds up the marks. Two valid scores within five marks qualify for their average."},
  {icon:ClipboardCheck, name:"Resolve exceptions", text:"A judge explains any manual decision. The platform keeps the original scores and records the decision in the audit log."},
];

function Workflow() {
  return (
    <section className="dl-content dl-wrap">
      <p className="dl-eyebrow">How it works</p>
      <h1>From submission to final score</h1>
      <div className="dl-steps">
        {steps.map(({icon:Icon,name,text},i) => (
          <article key={name}><div><Icon size={26}/><span>0{i+1}</span></div><h2>{name}</h2><p>{text}</p></article>
        ))}
      </div>
      <div className="dl-compare">
        <div><h2>Where is the cut-off?</h2><p>Both examples have complete, valid evidence.</p></div>
        <a href="#project-2"><span>80 and 85</span><strong>82.5 final</strong><ChevronRight/></a>
        <a href="#project-3"><span>78 and 85</span><strong>Judge review</strong><ChevronRight/></a>
      </div>
      <div className="dl-bottom"><a href="#overview"><ArrowLeft size={17}/>Overview</a><a href="#projects">Explore projects <ArrowRight size={17}/></a></div>
    </section>
  );
}

function Status({ result }: { result: string }) {
  return result ? <span className="dl-status"><CheckCircle2 size={16}/>Auto-finalized</span>
    : <span className="dl-status dl-review"><Scale size={16}/>Human review</span>;
}

function Projects({ filter, changeFilter }: { filter: number; changeFilter: (value:number)=>void }) {
  const filters = ["All projects","Auto-finalized","Human review"];
  const counts = [projects.length,projects.filter(p => p.result).length,projects.filter(p => !p.result).length];
  return (
    <section className="dl-content dl-wrap">
      <p className="dl-eyebrow">Smart Solutions Challenge</p>
      <h1>Project evaluations</h1>
      <p className="dl-sub">Select a project to compare scores and see why it was finalized or sent for review.</p>
      <div className="dl-filters" role="group" aria-label="Filter projects">
        {filters.map((name,i) => <button type="button" aria-pressed={filter===i} key={name} onClick={()=>changeFilter(i)}>
          {name} <span>{counts[i]}</span></button>)}
      </div>
      <div className="dl-table">
        <div className="dl-project dl-colheads"><span>Project and team</span><span>Evaluator A</span><span>Evaluator B</span><span>Decision</span><span>Final score</span></div>
        {projects.map((p,i) => {
          if (filter && (p.result ? 1 : 2) !== filter) return null;
          const Icon = icons[i];
          return (
            <a key={p.title} className="dl-project" href={`#project-${i+1}`}>
              <span className="dl-titlecell"><i><Icon size={22}/></i><span>{p.title}<small>{p.team}</small></span></span>
              <span className="dl-value"><small>A </small>{p.totalA}</span>
              <span className="dl-value"><small>B </small>{p.totalB}</span>
              <Status result={p.result}/>
              <strong>{p.result || "Pending"}</strong><ChevronRight size={19}/>
            </a>
          );
        })}
      </div>
      <p className="dl-footnote"><Folders size={16}/>Six sample submissions · Scripted scores · Read-only demo</p>
    </section>
  );
}

function Scorecard({ index, next }: { index: number; next: number }) {
  const p = projects[index];
  return (
    <section className="dl-content dl-wrap">
      <div className="dl-bottom dl-back"><a href="#projects"><ArrowLeft size={17}/>Project evaluations</a>
        <a href={`#project-${next+1}`}>Next project <ArrowRight size={17}/></a></div>
      <p className="dl-eyebrow">{p.team}</p><h1>{p.title}</h1>
      <p className="dl-sub">{p.desc}</p>
      <div className="dl-detail">
        <section className="dl-rubric">
          <h2>Rubric breakdown</h2>
          <div className="dl-grade dl-legend"><span>Criterion</span><span>Evaluator A</span><span>Evaluator B</span></div>
          {rubric.map(([name,max],i) => <div className="dl-grade" key={name}>
            <span>{name} <small>/{max}</small></span>
            {[p.a,p.b].map((grades,k) => <span key={k}>
              {grades[i] && <meter aria-label={`${name} score ${k ? "B" : "A"}`} max={max} value={Number(grades[i])}/>}
              {grades[i] || "—"}
            </span>)}
          </div>)}
          <div className="dl-grade dl-total"><span>Total <small>/100</small></span><strong>{p.totalA}</strong><strong>{p.totalB}</strong></div>
        </section>
        <div className="dl-side">
          <article><Status result={p.result}/><h2>{p.result ? <>{p.result} <small>/ 100</small></> : "Judge required"}</h2>
            <p>{p.reason}</p>{!p.result && <p>The judge must record a reason for the final score.</p>}
          </article>
          <article><h3><FileText size={18}/>Team submission · {p.source}</h3><p>{p.excerpt}</p></article>
        </div>
      </div>
      <p className="dl-footnote"><BadgeCheck size={16}/>Scripted example · The original evaluation records stay unchanged.</p>
    </section>
  );
}

function Fullscreen() {
  const [full,setFull] = useState(false);
  const [allowed,setAllowed] = useState(false);
  useEffect(() => {
    setAllowed(Boolean(document.fullscreenEnabled));
    const update = () => setFull(!!document.fullscreenElement);
    document.addEventListener("fullscreenchange",update);
    return () => document.removeEventListener("fullscreenchange",update);
  },[]);
  if (!allowed) return null;
  const title = full ? "Exit full screen" : "Full screen";
  return <button type="button" className="dl-square" title={title} aria-label={title}
    onClick={() => (full ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(()=>setAllowed(false))}>
    {full ? <Minimize size={18}/> : <Maximize size={18}/>}
  </button>;
}

export function Demo({ home, logoSrc }: { home?: string; logoSrc?: string }) {
  const [page,setPage] = useState("overview");
  const [filter,setFilter] = useState(0);
  useEffect(() => {
    const update = () => {
      setPage(location.hash.substring(1) || "overview");
      window.scrollTo({top:0,behavior:"instant"});
    };
    update();
    window.addEventListener("hashchange",update);
    return () => window.removeEventListener("hashchange",update);
  },[]);
  const index = projects.findIndex((_,i)=>page===`project-${i+1}`);
  const active = index >= 0 ? "projects" : page === "workflow" || page==="projects" ? page : "overview";
  const matching = projects.map((p,i)=> (!filter || (p.result ? 1:2)===filter) ? i : -1).filter(i=>i>=0);
  const next = matching[(matching.indexOf(index)+1)%matching.length];
  return (
    <div className="dl-demo">
      <header className="dl-header">
        <div className="dl-row dl-wrap">
          <a href="#overview" aria-label="Dual Lens and Calibo AI Academy overview"><Brand logoSrc={logoSrc}/></a>
          <nav className="dl-links dl-tabs" aria-label="Presentation">
            {nav.map(([url,text])=><a key={url} href={"#"+url} aria-current={active===url ? "page" : undefined}
              onClick={()=>{ if (url==="projects") setFilter(0); }}>{text}</a>)}
          </nav>
          <div className="dl-tools">
            <span className="dl-demo-flag" title="Scripted scores. No live AI calls.">Demo data</span>
            <Fullscreen/>
            {home && <a className="dl-square" href={home} aria-label="Exit demo" title="Exit demo"><X size={18}/></a>}
          </div>
        </div>
      </header>
      <main>
        {index>=0 ? <Scorecard index={index} next={next}/> : active==="workflow" ? <Workflow/> :
          active==="projects" ? <Projects filter={filter} changeFilter={setFilter}/> : <Stage workflow="#workflow"/>}
      </main>
    </div>
  );
}
