"""One-command launcher: starts the PriceTracker backend AND frontend together.

Usage:
    python start.py

What it does:
  1. Installs backend Python deps on first run (if uvicorn is missing).
  2. Installs frontend npm deps on first run (if node_modules is missing).
  3. Starts the FastAPI backend (:8001) and the Vite dev server (:5173).
  4. Opens your browser at http://localhost:5173.
  5. Stops BOTH when you press Ctrl+C (or close this window).

Works on Windows (cmd / PowerShell / Git Bash) and macOS / Linux.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT, "backend")
FRONTEND_DIR = os.path.join(ROOT, "frontend")
BACKEND_URL = "http://127.0.0.1:8001/api/health"
FRONTEND_URL = "http://localhost:5173"

BANNER = r"""
  ____            _          _____            _            _
 |  _ \ _ __ ___ (_)_   __  |_   _| __ __ _ | |_ ___  ___| |_ _ __ ___  ___
 | |_) | '__/ _ \| \ \ / /    | || '__/ _` || __/ _ \/ __| __| '__/ _ \/ _ \
 |  __/| | | (_) | |\ V /     | || | | (_| || ||  __/\__ \ |_| | | (_) |  __/
 |_|   |_|  \___/|_| \_/      |_||_|  \__,_| \__\___||___/\__|_|  \___/ \___|
"""


def log(msg: str) -> None:
    print(f"[start] {msg}")


def run(cmd, cwd, check=True):
    """Run a one-off command (installs) with live output."""
    log(f"running: {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=cwd)
    if check and proc.returncode != 0:
        raise SystemExit(f"Command failed with exit code {proc.returncode}: {' '.join(cmd)}")


def ensure_backend_deps() -> None:
    if importlib.util.find_spec("uvicorn"):
        log("backend deps OK (uvicorn found)")
        return
    log("installing backend dependencies (first run, one time)…")
    run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], BACKEND_DIR)


def ensure_frontend_deps() -> None:
    if os.path.isdir(os.path.join(FRONTEND_DIR, "node_modules")):
        log("frontend deps OK (node_modules found)")
        return
    npm = shutil.which("npm") or "npm"
    log("installing frontend dependencies (first run, one time)…")
    run([npm, "install"], FRONTEND_DIR)


def kill_tree(proc: subprocess.Popen) -> None:
    """Terminate a process and (on Windows) its whole child tree."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def open_browser_soon() -> None:
    time.sleep(3.5)

    def _open():
        try:
            webbrowser.open(FRONTEND_URL)
        except Exception:
            pass

    threading.Thread(target=_open, daemon=True).start()


def main() -> None:
    print(BANNER)
    log("PriceTracker launcher")
    log(f"repo:   {ROOT}")

    # Sanity checks first — fail with a friendly message before spawning anything.
    if not os.path.isdir(BACKEND_DIR):
        raise SystemExit(f"Backend folder not found: {BACKEND_DIR}")
    if not os.path.isdir(FRONTEND_DIR):
        raise SystemExit(f"Frontend folder not found: {FRONTEND_DIR}")
    if shutil.which("python") is None and sys.executable is None:
        raise SystemExit("Python not found on PATH. Install Python 3.12+ from python.org.")
    if shutil.which("npm") is None:
        raise SystemExit("npm not found on PATH. Install Node.js 18+ from nodejs.org.")

    ensure_backend_deps()
    ensure_frontend_deps()

    log("starting backend on :8001 …")
    backend = subprocess.Popen([sys.executable, "server.py"], cwd=BACKEND_DIR)

    time.sleep(2)

    log("starting frontend on :5173 …")
    npm = shutil.which("npm") or "npm"
    frontend = subprocess.Popen([npm, "run", "dev"], cwd=FRONTEND_DIR)

    log("")
    log("Both servers are starting. Open:")
    log(f"    Dashboard:  {FRONTEND_URL}")
    log(f"    Backend:    {BACKEND_URL}")
    log("")
    log("Press Ctrl+C (twice) to stop everything.")
    log("")

    open_browser_soon()

    try:
        while True:
            if backend.poll() is not None:
                log("backend exited unexpectedly — see the error above.")
                break
            if frontend.poll() is not None:
                log("frontend exited unexpectedly — see the error above.")
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        log("stopping…")
    finally:
        kill_tree(frontend)
        kill_tree(backend)
        log("both servers stopped. Goodbye!")


if __name__ == "__main__":
    main()
