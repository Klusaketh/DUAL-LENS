// Only bundle the scripted examples. No auth client, API, real submissions or deployment secrets.
import { build } from "esbuild";
import { copyFile, mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

process.chdir(fileURLToPath(new URL("../", import.meta.url)));
const out = "dist-demo";
await mkdir(out, { recursive: true });

await build({
  stdin: {
    contents: `import {createRoot} from "react-dom/client";
      import {Demo} from "./presentation/Demo";
      createRoot(document.getElementById("app")).render(<Demo/>);`,
    resolveDir: process.cwd(), loader: "tsx"
  },
  bundle: true,
  minify: true,
  jsx: "automatic",
  define: {"process.env.NODE_ENV": '"production"'},
  outfile: `${out}/demo.js`,
  legalComments: "inline",
  target: "es2020"
});

const read = file => readFile(file, "utf8");
const baseStyle = `@font-face{font-family:Geist;src:url('./geist.woff2') format('woff2');font-weight:100 900;font-display:swap}
*{box-sizing:border-box}body{margin:0;color:#101b33;background:#f4f6fb;font-family:Geist,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
h1,h2,h3,p{margin:0}a{color:inherit;text-decoration:none}svg,img{display:block}
button{border:0;background:none;padding:0;cursor:pointer;font:inherit;color:inherit}
a:focus-visible,button:focus-visible{outline:3px solid #2563df;outline-offset:4px}
.fallback{margin:10vh auto;max-width:40rem;padding:24px;line-height:1.6}`;
await writeFile(`${out}/demo.css`, [baseStyle, await read("presentation/stage.css"), await read("presentation/demo.css")].join("\n"));
await copyFile("node_modules/geist/dist/fonts/geist-sans/Geist-Variable.woff2", `${out}/geist.woff2`);
await copyFile("public/calibo-ai-academy.png", `${out}/calibo-ai-academy.png`);
await copyFile("app/icon.svg", `${out}/icon.svg`);
const licenses = await Promise.all(["react/LICENSE", "react-dom/LICENSE", "scheduler/LICENSE", "geist/LICENSE.txt", "lucide-react/LICENSE"]
  .map(file => read(`node_modules/${file}`)));
await writeFile(`${out}/licenses.txt`, licenses.join("\n\n"));
await writeFile(`${out}/index.html`, `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#071328"><meta name="robots" content="noindex,nofollow">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'none'; connect-src 'none'">
<title>Dual Lens · Calibo AI Academy</title>
<meta name="description" content="Explore six sample hackathon submissions and see how independent scores go to automatic or human review.">
<link rel="icon" href="/icon.svg"><link rel="stylesheet" href="/demo.css">
<script defer src="/demo.js"></script></head>
<body><div id="app"><main class="fallback"><h1>Dual Lens</h1>
<p>Two independent scores. One approved rubric. Six sample projects.</p>
<noscript>Enable JavaScript to explore the demo.</noscript></main></div></body></html>`);
