"""mapb lab dev | mapb lab heldout | mapb lock check | mapb report | mapb smoke"""

from __future__ import annotations

import argparse
import json

from mapb.lab import report
from mapb.lab.run import run_world


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="mapb")
    sub = ap.add_subparsers(dest="cmd", required=True)
    lab = sub.add_parser("lab")
    lab.add_argument("split", choices=["dev", "heldout"])
    lock = sub.add_parser("lock")
    lock.add_argument("action", choices=["check"])
    sub.add_parser("report")
    sub.add_parser("smoke")
    a = ap.parse_args(argv)
    if a.cmd == "lab" and a.split == "dev":
        r = report.write("dev")
        print(json.dumps({k: v["eur_per_media_minute"] for k, v in r["designs"].items()}, indent=1))
    elif a.cmd == "lab":
        print("held-out lock:", report.lock_heldout())
    elif a.cmd == "lock":
        ok = report.check_lock()
        print("held-out results match the lock" if ok else "held-out results DO NOT match the lock")
        raise SystemExit(0 if ok else 1)
    elif a.cmd == "report":
        report.update_readme()
        print("README results block updated")
    else:
        r = run_world("dev", 1)
        p, v = r["designs"]["platform"], r["designs"]["vendor_only"]
        assert p["eur_per_media_minute"] < v["eur_per_media_minute"] and p["regressed_share"] == 0
        print("smoke ok:", p["eur_per_media_minute"], "vs", v["eur_per_media_minute"])


if __name__ == "__main__":
    main()
