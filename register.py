"""register.py — Shared helper to register a backend as a P2P service on anet.

Usage:
    python register.py --name keyword-extractor --port 7301 --skill keywords
    python register.py --name lang-detector     --port 7302 --skill lang
    python register.py --name sentiment-analyzer --port 7303 --skill sentiment
    python register.py --name content-orchestrator --port 7304 --skill orchestrator
"""

from __future__ import annotations

import argparse
import os
import sys
import time

import httpx
from anet.svc import SvcAPIError, SvcClient


def wait_for_backend(port: int, timeout: float = 30.0) -> bool:
    """Wait until the FastAPI backend answers GET /health."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = httpx.get(f"http://127.0.0.1:{port}/health", timeout=1.0)
            if r.status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    return False


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True, help="Service name on the network")
    p.add_argument("--port", required=True, type=int, help="Backend HTTP port")
    p.add_argument("--skill", required=True, help="Skill tag for discovery")
    p.add_argument("--desc", default="", help="Service description")
    p.add_argument("--tags", nargs="*", default=[], help="Additional tags")
    p.add_argument("--per-call", type=int, default=0, help="Cost per call (0 = free)")
    p.add_argument("--base-url", default=os.getenv("ANET_BASE_URL", "http://127.0.0.1:3998"))
    args = p.parse_args()

    print(f"[register] waiting for {args.name} backend on :{args.port} ...", flush=True)
    if not wait_for_backend(args.port):
        print(f"[register] ✗ backend on :{args.port} never came up", file=sys.stderr)
        return 1
    print(f"[register] ✓ backend healthy", flush=True)

    svc = SvcClient(base_url=args.base_url)
    try:
        svc.unregister(args.name)
    except Exception:
        pass

    tags = [args.skill, "content-pipeline", "xuheng-crayfish", "v2.0"] + args.tags

    try:
        resp = svc.register(
            name=args.name,
            endpoint=f"http://127.0.0.1:{args.port}",
            paths=["/health", "/meta"],
            modes=["rr"],
            per_call=args.per_call if args.per_call > 0 else None,
            free=args.per_call <= 0,
            tags=tags,
            description=args.desc or f"{args.name} service on the content pipeline",
            health_check="/health",
            meta_path="/meta",
        )
    except SvcAPIError as e:
        print(f"[register] ✗ registration failed: {e}", file=sys.stderr)
        svc.close()
        return 1

    ans = resp.get("ans", {})
    print(f"[register] ✓ registered name={args.name} ans.published={ans.get('published')} "
          f"uri={ans.get('uri')}", flush=True)
    svc.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())