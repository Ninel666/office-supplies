"""
Demo: fire many simultaneous stock-out requests for the SAME supply_id to surface
Redis lock contention: "System busy, please try again later (lock acquisition failed)".

Prerequisites:
  - Flask API running (e.g. http://127.0.0.1:5000)
  - Redis running (locks use Redis SET NX)
  - MySQL running
  - JWT for a user that may call POST /api/inventory/stock-out (warehouse / admin / super_admin)
  - Enough on-hand stock for supply_id (otherwise you only see "Insufficient stock")

Get TOKEN from browser: DevTools -> Application -> Session Storage -> token

Example:
  python tools/concurrency_stock_out_demo.py --token eyJ... --supply-id 1 --workers 50
"""
from __future__ import annotations

import argparse
import json
import threading
import urllib.error
import urllib.request
from collections import Counter


def _post(base: str, path: str, token: str, body: dict) -> tuple[int, str]:
    req = urllib.request.Request(
        f"{base.rstrip('/')}{path}",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def main() -> None:
    p = argparse.ArgumentParser(description="Parallel stock-out to demo Redis lock contention")
    p.add_argument("--base-url", default="http://127.0.0.1:5000", help="Flask base URL")
    p.add_argument("--token", required=True, help="JWT access token (warehouse/admin)")
    p.add_argument("--supply-id", type=int, required=True)
    p.add_argument("--quantity", type=int, default=1)
    p.add_argument("--workers", type=int, default=50, help="parallel threads (try 40–80)")
    args = p.parse_args()

    barrier = threading.Barrier(args.workers)
    labels: list[str] = []
    lock = threading.Lock()

    def worker(idx: int) -> None:
        barrier.wait()
        code, text = _post(
            args.base_url,
            "/api/inventory/stock-out",
            args.token,
            {
                "supply_id": args.supply_id,
                "quantity": args.quantity,
                "remarks": f"concurrency-demo-{idx}",
            },
        )
        msg = ""
        try:
            data = json.loads(text)
            msg = str(data.get("message") or "")
        except json.JSONDecodeError:
            msg = text[:200]

        if code == 200:
            tag = "200_ok"
        elif "lock acquisition failed" in msg.lower() or msg.startswith("System busy"):
            tag = "409_busy_lock"
        elif "insufficient" in msg.lower() or "only" in msg.lower() and "available" in msg.lower():
            tag = "400_insufficient_stock"
        else:
            tag = f"http_{code}"

        with lock:
            labels.append(tag)
            print(f"[{idx:03d}] HTTP {code} | {msg[:120]}")

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(args.workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    print("\n--- summary ---")
    for k, v in Counter(labels).most_common():
        print(f"  {k}: {v}")
    if "409_busy_lock" not in labels:
        print(
            "\nNote: No lock-busy responses. Try: larger --workers (e.g. 80), "
            "ensure Redis is up, stock >> workers, and Flask handles requests concurrently "
            "(avoid a single-threaded server configuration)."
        )


if __name__ == "__main__":
    main()
