// Starts the API for the browser tests: new demo database, scripted evaluators, invented accounts.
import { execFileSync, spawn } from "node:child_process";
import { mkdirSync, openSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const state = join(import.meta.dirname, ".state");
const python = process.env.PYTHON || "python";
const options = {
  cwd: join(import.meta.dirname, "..", "..", "backend"),
  env: {
    ...process.env, AI_MODE: "mock", AUTH_MODE: "demo", STORAGE_MODE: "local", DEPLOYMENT_MODE: "local", JOB_MODE: "inline",
    MOCK_DELAY_SECONDS: "0.2", CORS_ORIGINS: "http://localhost:3100", PYTHONPATH: ".",
    DATABASE_URL: `sqlite:///${join(state, "browser-tests.db").replaceAll("\\", "/")}`, UPLOAD_DIR: join(state, "uploads"),
    JWT_SECRET: "only-for-browser-tests-0123456789-abcdef",
  },
};

rmSync(state, { recursive: true, force: true });
mkdirSync(state);
const printed = execFileSync(python, ["-m", "app.seed", "--demo"], { ...options, encoding: "utf8" });
const people = [...printed.matchAll(/^\s+(student|organizer|evaluator|admin)\s+(\S+)\s+(\S+)$/gm)];
writeFileSync(join(state, "people.json"), JSON.stringify(Object.fromEntries(people.map(([, role, email, password]) => [role, { email, password }]))));

// The log goes into a file, so that the results of the tests stay readable.
const log = openSync(join(state, "api.log"), "w");
const server = spawn(python, ["-m", "uvicorn", "app.main:app", "--port", "8000"], { ...options, stdio: ["ignore", log, log] });
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => server.kill());
server.on("exit", (code) => process.exit(code ?? 0));
