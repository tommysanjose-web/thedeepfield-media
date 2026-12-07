#!/usr/bin/env python3
"""Spoolman filament check for The Deep Field prints (runs on the home server; stdlib only).

  SPOOLMAN_URL=http://localhost:7912 python3 filament_check.py report          # low / empty / untracked spools
  SPOOLMAN_URL=... python3 filament_check.py check dumbo-octopus [--scale 1.25] # enough for this model?
  SPOOLMAN_URL=... python3 filament_check.py check-all                          # every model in filament_needs.json
  SPOOLMAN_URL=... python3 filament_check.py matches                            # which spools each need matches (setup aid)

Exit code: 0 = all OK, 1 = something short/missing (handy for cron or Damian).
Needs + estimates: filament_needs.json next to this script (edit freely; replace est_g with slicer numbers).
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

URL = os.environ.get("SPOOLMAN_URL", "http://localhost:7912").rstrip("/")
NEEDS = json.loads((Path(__file__).parent / "filament_needs.json").read_text())
LOW = int(os.environ.get("LOW_STOCK_G", NEEDS.get("low_stock_g", 150)))


def spools():
    with urllib.request.urlopen(f"{URL}/api/v1/spool", timeout=20) as r:
        data = json.load(r)
    out = []
    for s in data:
        if s.get("archived"):
            continue
        f = s.get("filament") or {}
        vendor = (f.get("vendor") or {}).get("name", "")
        name = f.get("name", "")
        parts = [name if name.lower().startswith(vendor.lower()) else f"{vendor} {name}".strip()]
        parts += [x for x in (f.get("material", ""), f.get("color_name") or "") if x and x.lower() not in name.lower()]
        label = " ".join(x for x in parts if x)
        out.append({"id": s.get("id"), "label": label, "text": label.lower(),
                    "remaining": s.get("remaining_weight"), "location": s.get("location") or "unassigned"})
    return out


def matching(all_spools, words):
    return [s for s in all_spools if all(w.lower() in s["text"] for w in words)]


def grams(ss):
    return sum(float(s["remaining"] or 0) for s in ss)


def check_model(all_spools, name, scale=1.0, quiet=False):
    ok = True
    print(f"\n{name} (scale ×{scale:g})")
    for need in NEEDS["models"][name]:
        want = need["est_g"] * scale ** 3  # volume scales with the cube of size
        options = [need["match"]] + need.get("alt", [])
        chosen = None
        for words in options:
            ss = matching(all_spools, words)
            if ss and grams(ss) >= want:
                chosen = (words, ss)
                break
        if chosen:
            words, ss = chosen
            alt = "" if words == need["match"] else "  (substitute)"
            print(f"  OK      {need['role']:28} need ~{want:5.0f} g  have {grams(ss):6.0f} g  [{', '.join(s['label'] for s in ss)}]{alt}")
        else:
            ok = False
            have = grams(matching(all_spools, need["match"]))
            state = "SHORT" if have else "MISSING"
            print(f"  {state:7} {need['role']:28} need ~{want:5.0f} g  have {have:6.0f} g  (looking for: {' + '.join(need['match'])})")
    return ok


def report(all_spools):
    low = [s for s in all_spools if s["remaining"] is not None and 0 < float(s["remaining"]) < LOW]
    zero = [s for s in all_spools if s["remaining"] is None or float(s["remaining"]) <= 0]
    print(f"Spoolman report: {len(all_spools)} active spools, low threshold {LOW} g")
    print("\nLOW (running out):" if low else "\nLOW: none")
    for s in sorted(low, key=lambda s: float(s["remaining"])):
        print(f"  #{s['id']:<4} {float(s['remaining']):6.0f} g  {s['label']}  @ {s['location']}")
    print("\nEMPTY or UNTRACKED (0 g / no weight):" if zero else "\nEMPTY/UNTRACKED: none")
    for s in zero:
        print(f"  #{s['id']:<4} {s['label']}  @ {s['location']}  (archive it if empty, or set its weight)")
    return not low and not zero


def main():
    a = sys.argv[1:]
    cmd = a[0] if a else "report"
    scale = float(a[a.index("--scale") + 1]) if "--scale" in a else 1.0
    all_spools = spools()
    if cmd == "report":
        ok = report(all_spools)
    elif cmd == "check":
        ok = check_model(all_spools, a[1], scale)
    elif cmd == "check-all":
        ok = all([check_model(all_spools, m, scale) for m in NEEDS["models"]])
    elif cmd == "matches":
        ok = True
        for m, needs in NEEDS["models"].items():
            for n in needs:
                ss = matching(all_spools, n["match"])
                print(f"{m:18} {n['role']:28} -> {', '.join('#' + str(s['id']) + ' ' + s['label'] for s in ss) or 'NO MATCH'}")
    else:
        sys.exit(__doc__)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
