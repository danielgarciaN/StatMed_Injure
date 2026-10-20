"""Run browser checks against owned, isolated mock servers and always stop them."""

import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def stop(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def wait_ready(url: str, process: subprocess.Popen, logs: Path) -> None:
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Server exited before becoming ready. See {logs}")
        try:
            with urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Server startup timed out. See {logs}")


def main() -> None:
    node = shutil.which("node")
    next_cli = FRONTEND / "node_modules/next/dist/bin/next"
    playwright_cli = FRONTEND / "node_modules/@playwright/test/cli.js"
    if not node or not next_cli.exists() or not playwright_cli.exists():
        raise SystemExit("Node and frontend dependencies are required. Run scripts/setup.ps1.")
    if not (FRONTEND / ".next/BUILD_ID").exists():
        raise SystemExit("A frontend build is required: npm run build in frontend/.")

    logs = ROOT / ".artifacts" / f"smoke-{uuid4().hex[:8]}"
    logs.mkdir(parents=True)
    api_port = free_port()
    backend = frontend = None
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    env = {
        **os.environ,
        "DATA_SOURCE": "mock",
        "APP_ENV": "test",
        "DATABASE_URL": "",
        "API_ACCESS_TOKEN": secrets.token_urlsafe(32),
        "API_BASE_URL": f"http://127.0.0.1:{api_port}",
        "NEXT_TELEMETRY_DISABLED": "1",
    }
    with ExitStack() as stack:
        try:
            backend_log = stack.enter_context((logs / "backend.log").open("w", encoding="utf-8"))
            backend = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--app-dir",
                    "backend",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(api_port),
                ],
                cwd=ROOT,
                env=env,
                stdout=backend_log,
                stderr=subprocess.STDOUT,
                creationflags=flags,
            )
            wait_ready(f"{env['API_BASE_URL']}/health", backend, logs)
            web_port = free_port()
            env["PLAYWRIGHT_BASE_URL"] = f"http://127.0.0.1:{web_port}"
            frontend_log = stack.enter_context((logs / "frontend.log").open("w", encoding="utf-8"))
            frontend = subprocess.Popen(
                [node, str(next_cli), "start", "--hostname", "127.0.0.1", "--port", str(web_port)],
                cwd=FRONTEND,
                env=env,
                stdout=frontend_log,
                stderr=subprocess.STDOUT,
                creationflags=flags,
            )
            wait_ready(env["PLAYWRIGHT_BASE_URL"], frontend, logs)
            subprocess.run(
                [node, str(playwright_cli), "test", "monitoring.spec.ts"],
                cwd=FRONTEND,
                env=env,
                check=True,
                timeout=390,
            )
            stop(backend)
            subprocess.run(
                [node, str(playwright_cli), "test", "offline.spec.ts"],
                cwd=FRONTEND,
                env={**env, "API_OFFLINE_TEST": "1"},
                check=True,
                timeout=390,
            )
            print("Browser checks passed with API online and offline. Synthetic data only.")
        finally:
            stop(frontend)
            stop(backend)
            print(f"Owned servers stopped. Logs: {logs.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
