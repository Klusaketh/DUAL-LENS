"use client";

import { ArrowUpRight, Menu } from "lucide-react";
import { useRef } from "react";
import { Brand } from "@/components/Logo";
import { useMockMode } from "@/lib/health";
import { PlatformLink } from "./PlatformLink";

export function SiteHeader() {
  const menu = useRef<HTMLDetailsElement>(null);
  const mock = useMockMode();
  const links = <>
    <a href="#process">How it works</a>
    <a href="#scoring">Scoring</a>
    <a href="#capabilities">Features</a>
    <a href="#trust">Trust</a>
  </>;
  return (
    <header className="dl-header">
      <div className="dl-wrap dl-row">
        <a href="/" aria-label="Dual Lens and Calibo AI Academy home"><Brand/></a>
        <nav className="dl-links" aria-label="Main">{links}</nav>
        <div className="dl-tools">
          {mock && <span className="dl-demo-flag" title="Scripted examples. No live AI calls.">Demo mode</span>}
          <PlatformLink className="dl-login" signedIn="Dashboard">Log in <ArrowUpRight size={16}/></PlatformLink>
          <details className="dl-menu" ref={menu} onKeyDown={event => {
            if (event.key === "Escape" && menu.current) menu.current.open = false;
          }}>
            <summary aria-label="Menu"><Menu size={20}/></summary>
            <nav aria-label="Mobile" onClick={() => { if (menu.current) menu.current.open = false; }}>{links}
              {mock && <span className="dl-demo-flag">Demo mode</span>}
            </nav>
          </details>
        </div>
      </div>
    </header>
  );
}
