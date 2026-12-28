"""Start a temporary four-role rehearsal using the installed local project dependencies."""
import argparse
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parent
API = ROOT / "backend"
WEB = ROOT / "frontend"
LOCAL = "127.0.0.1"
HOME = "http://localhost:3100"


def ensure_free(port: int) -> None:
    with socket.socket() as probe:
        try:
            probe.bind((LOCAL, port))
        except OSError:
            raise SystemExit(f"Port {port} is unavailable. Stop the other server first.") from None


def ready(process: subprocess.Popen, url: str) -> None:
    client = build_opener(ProxyHandler({}))
    for _ in range(100):
        if process.poll() is not None:
            raise SystemExit(f"The process for {url} stopped. Check its output above.")
        try:
            with client.open(url, timeout=2) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(0.4)
    raise SystemExit(f"Timed out waiting for {url}.")


def stop(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Test both servers and exit without showing passwords.")
    args = parser.parse_args()
    python = API / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    interpreter = str(python) if python.is_file() else sys.executable
    node = shutil.which("node")
    next_js = WEB / "node_modules/next/dist/bin/next"
    if not node or not next_js.is_file():
        raise SystemExit("Install the frontend and backend dependencies as shown in README.md first.")
    if any(path.name != ".env.example" for base in (WEB, API) for path in base.glob(".env*")):
        raise SystemExit("Use the temporary demo in a fresh project folder without custom .env files.")
    ensure_free(8000)
    ensure_free(3100)
    with TemporaryDirectory(prefix="dual-lens-demo-") as temp:
        folder = Path(temp)
        env = {key: value for key, value in os.environ.items() if not key.startswith((
            "NEXT_PUBLIC_", "SUPABASE_", "OPENAI_", "ANTHROPIC_", "GITHUB_TOKEN", "MIGRATION_DATABASE_URL"
        ))}
        env.update(
            AI_MODE="mock", AUTH_MODE="demo", STORAGE_MODE="local", DEPLOYMENT_MODE="local", JOB_MODE="inline",
            DATABASE_URL="sqlite:///" + (folder / "demo.db").as_posix(), UPLOAD_DIR=str(folder / "uploads"),
            CORS_ORIGINS=HOME, JWT_SECRET=secrets.token_urlsafe(48), MOCK_DELAY_SECONDS="0.4",
        )
        web_env = {key: value for key, value in env.items() if key not in {"JWT_SECRET", "DATABASE_URL", "UPLOAD_DIR"}}
        web_env.update(NEXT_TELEMETRY_DISABLED="1", NEXT_PUBLIC_AUTH_MODE="demo",
                       NEXT_PUBLIC_API_URL="http://localhost:8000/api/v1")
        print("Preparing an isolated rehearsal with six sample submissions.", flush=True)
        subprocess.run([node, str(next_js), "build"], env=web_env, cwd=WEB, check=True)
        subprocess.run([interpreter, "-m", "app.seed", "--demo"], cwd=API, env=env,
                       stdout=subprocess.DEVNULL if args.check else None, check=True)
        processes = []
        try:
            processes.append(subprocess.Popen([interpreter, "-m", "uvicorn", "app.main:app",
                                               "--host", LOCAL, "--port", "8000"], cwd=API, env=env))
            ready(processes[0], "http://127.0.0.1:8000/api/v1/ready")
            processes.append(subprocess.Popen([node, str(next_js), "start", "-H", LOCAL, "-p", "3100"],
                                              cwd=WEB, env=web_env))
            ready(processes[1], "http://127.0.0.1:3100/login")
            if args.check:
                print("Ready. Both local servers answered.")
                return
            print(f"\nOpen {HOME}/login in separate tabs using the temporary accounts printed above.")
            print(f"Use {HOME}/presentation for the walkthrough. Ctrl+C ends this demo and removes its data.", flush=True)
            while all(p.poll() is None for p in processes):
                time.sleep(1)
            raise SystemExit("A server stopped. See the message above.")
        finally:
            for process in reversed(processes):
                stop(process)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Rehearsal ended.")
