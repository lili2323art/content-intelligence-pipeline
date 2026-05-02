"""client.py — Call the content-orchestrator (Agent D) and pretty-print results.

Usage:
    python client.py "Your text to analyze here"
    python client.py --direct "Your text to analyze here"   # skip P2P, call agents directly

The client discovers Agent D by skill="orchestrator" on the P2P network,
or can fall back to direct HTTP calls when --direct is used.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import httpx
from anet.svc import SvcClient


def call_via_p2p(text: str, base_url: str) -> dict:
    """Discover the orchestrator on the P2P mesh, then call it.
    
    Falls back to direct HTTP if P2P dial fails (common in local dev
    where the libp2p node may not have routable addresses).
    """
    svc = SvcClient(base_url=base_url)
    try:
        peers = svc.discover(skill="orchestrator")
        if not peers:
            print("[client] No orchestrator found on the network!", file=sys.stderr)
            print("[client] Make sure Agent D is registered.", file=sys.stderr)
            sys.exit(1)

        target = peers[0]
        peer_id = target["peer_id"]
        svc_name = target["services"][0]["name"]
        endpoint = target["services"][0].get("endpoint", "")
        print(f"[client] Found orchestrator: {svc_name} on {peer_id[:18]}…")

        # Try P2P call first
        try:
            resp = svc.call(peer_id, svc_name, "/analyze", method="POST",
                            body={"text": text, "use_p2p": True})
            return resp
        except Exception as p2p_err:
            print(f"[client] P2P dial failed ({p2p_err}), falling back to direct HTTP…")
            # Extract port from endpoint URL and call directly
            import urllib.parse
            parsed = urllib.parse.urlparse(endpoint)
            port = parsed.port or 7304
            return call_via_http(text, port=port)
    finally:
        svc.close()


def call_via_http(text: str, port: int = 7304) -> dict:
    """Call the orchestrator directly via HTTP (bypass P2P discovery)."""
    r = httpx.post(f"http://127.0.0.1:{port}/analyze",
                   json={"text": text, "use_p2p": False}, timeout=30.0)
    return r.json()


def print_report(data: dict) -> None:
    """Pretty-print the content intelligence report."""
    report = data.get("report", {})
    print("\n" + "=" * 60)
    print("  🦞 CONTENT INTELLIGENCE REPORT")
    print("=" * 60)
    print(f"\n  📝 Text preview: {data.get('text_preview', '')[:80]}...")
    print(f"\n  📊 {report.get('summary', 'N/A')}")
    print(f"\n  🌐 Language:   {report.get('language', 'N/A')}")
    print(f"  💭 Sentiment:  {report.get('sentiment', 'N/A')} {data.get('sentiment', {}).get('emoji', '')}")
    print(f"  📈 Score:      {report.get('sentiment_score', 'N/A')}")
    print(f"  🔑 Keywords:   {', '.join(report.get('top_keywords', []))}")
    print(f"  ⏱  Pipeline:   {report.get('pipeline_ms', '?')}ms")

    if report.get("errors"):
        print(f"\n  ⚠  Warnings:   {report['errors']}")

    print("\n" + "=" * 60)
    print("  Full JSON response:")
    print("=" * 60)
    print(json.dumps(data, indent=2, ensure_ascii=False)[:2000])


def main() -> int:
    p = argparse.ArgumentParser(description="Content Intelligence Pipeline Client")
    p.add_argument("text", help="Text to analyze")
    p.add_argument("--direct", action="store_true",
                   help="Call agents directly via HTTP instead of P2P")
    p.add_argument("--base-url", default=os.getenv("ANET_BASE_URL", "http://127.0.0.1:3998"))
    args = p.parse_args()

    if args.direct:
        print("[client] Calling orchestrator via direct HTTP...")
        data = call_via_http(args.text)
    else:
        print("[client] Discovering orchestrator on P2P network...")
        data = call_via_p2p(args.text, args.base_url)

    if "error" in data:
        print(f"[client] Error: {data['error']}", file=sys.stderr)
        return 1

    print_report(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())