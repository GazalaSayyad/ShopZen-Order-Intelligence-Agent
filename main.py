"""
main.py — Application entry point for the E-Commerce Order Intelligence Agent Team.

Usage:
    python main.py                  # Production frontend at :8080
    python main.py --dev-ui         # Production frontend at :8080  +  ADK Dev UI at :8081
    python main.py --port 9000      # Custom port

How it works:
    - Port 8080 → serves YOUR custom frontend (frontend/index.html or index.html)
                  AND all ADK REST API endpoints (/run, /run_sse, /list-apps, etc.)
    - Port 8081 → ADK's built-in /dev/ui (only with --dev-ui flag)
"""

import os
import sys
import threading
import argparse

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from google.adk.cli.fast_api import get_fast_api_app

# ── Parse CLI args ONLY when run as __main__ ─────────────────────────────────
# When uvicorn imports this as a module (e.g. uvicorn main:app), argparse
# must NOT run — it would try to parse uvicorn's own CLI args and crash.
_args_port       = int(os.environ.get("PORT", 8080))
_args_dev_ui     = False
_args_dev_ui_port = 8081

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ShopZen Order Intelligence Agent")
    parser.add_argument("--dev-ui", action="store_true",
                        help="Also launch ADK Dev UI on port 8081")
    parser.add_argument("--port", type=int, default=_args_port,
                        help="Port for the main server (default: 8080)")
    parser.add_argument("--dev-ui-port", type=int, default=8081,
                        help="Port for ADK Dev UI (default: 8081)")
    _parsed = parser.parse_args()
    _args_port        = _parsed.port
    _args_dev_ui      = _parsed.dev_ui
    _args_dev_ui_port = _parsed.dev_ui_port

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
AGENT_DIR = BASE_DIR      # ADK discovers workflow_agents/ relative to this

SESSION_SERVICE_URI = "sqlite:///./sessions.db"
ALLOWED_ORIGINS     = ["*"]

# ── Build the main FastAPI app ────────────────────────────────────────────────
# web=False → no ADK dev UI on this port (we serve our own index.html)
# All ADK REST endpoints (/run, /run_sse, /list-apps, /apps/...) are
# always registered regardless of the web= flag.
app: FastAPI = get_fast_api_app(
    agents_dir=AGENT_DIR,
    session_service_uri=SESSION_SERVICE_URI,
    allow_origins=ALLOWED_ORIGINS,
    web=False,
)

# ── Serve the production frontend ─────────────────────────────────────────────
def _find_index() -> str | None:
    """Locate index.html — support both flat and nested layouts."""
    for candidate in [
        os.path.join(BASE_DIR, "frontend", "index.html"),
        os.path.join(BASE_DIR, "index.html"),
    ]:
        if os.path.exists(candidate):
            return candidate
    return None

@app.get("/")
async def serve_root():
    """Serve the ShopZen production dashboard."""
    path = _find_index()
    if path:
        return FileResponse(path, media_type="text/html")
    return HTMLResponse(
        "<h2>index.html not found</h2>"
        "<p>Place <code>index.html</code> next to <code>main.py</code> "
        "or inside a <code>frontend/</code> subfolder.</p>",
        status_code=404,
    )

# Serve static assets from frontend/ (CSS, JS, images if any)
_frontend_dir = os.path.join(BASE_DIR, "frontend")
if os.path.isdir(_frontend_dir):
    app.mount("/static", StaticFiles(directory=_frontend_dir), name="static")


@app.get("/health")
async def health():
    return {"status": "ok"}

# ── ADK Dev UI app (optional, port 8081) ─────────────────────────────────────
def _build_dev_ui_app() -> FastAPI:
    dev_app: FastAPI = get_fast_api_app(
        agents_dir=AGENT_DIR,
        session_service_uri=SESSION_SERVICE_URI,
        allow_origins=ALLOWED_ORIGINS,
        web=True,   # This enables /dev/ui
    )
    return dev_app

def _run_dev_ui(port: int):
    dev_app = _build_dev_ui_app()
    print(f"  🛠  ADK Dev UI  →  http://localhost:{port}/dev/ui")
    uvicorn.run(dev_app, host="0.0.0.0", port=port, log_level="warning")


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print()
    print("╔══════════════════════════════════════════════════════╗")
    print("║        ShopZen — Order Intelligence Agent            ║")
    print("╠══════════════════════════════════════════════════════╣")
    print(f"  🌐  Production UI  →  http://localhost:{_args_port}/")
    print(f"  📡  ADK API        →  http://localhost:{_args_port}/list-apps")
    print(f"  🏥  Health check   →  http://localhost:{_args_port}/health")

    if _args_dev_ui:
        dev_thread = threading.Thread(
            target=_run_dev_ui,
            args=(_args_dev_ui_port,),
            daemon=True,
        )
        dev_thread.start()
    else:
        print()
        print("  💡  Tip: run with --dev-ui to also open ADK's agent")
        print(f"      explorer at http://localhost:{_args_dev_ui_port}/dev/ui")

    print("╚══════════════════════════════════════════════════════╝")
    print()
    uvicorn.run(app, host="0.0.0.0", port=_args_port)