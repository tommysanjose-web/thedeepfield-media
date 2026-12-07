# Handoff: Spoolman filament check (home server)

**For:** Codex (server access) and Damian. **Script:** `homelab/filament_check.py` (Python 3 stdlib only, no installs).
**Data:** `homelab/filament_needs.json` (what each model needs; edit freely).

## 1. Install (Codex, 5 min)
```bash
cd /opt/thedeepfield-media && git pull
export SPOOLMAN_URL=http://<spoolman-host>:<port>     # the URL you use for Spoolman's web UI (default port 7912)
python3 homelab/filament_check.py report
```
✅ Lists active spools; flags LOW (<150 g), EMPTY/UNTRACKED (0 g) spools with their location.
Put the URL in `/opt/thedeepfield-media/homelab/.env` as `SPOOLMAN_URL=...` (git-ignored) for the cron job below.

## 2. Tune the matching to your Spoolman names (Codex, 10 min)
```bash
python3 homelab/filament_check.py matches
```
Every need should map to at least one spool once this week's Bambu order is registered in Spoolman.
- `NO MATCH` for a filament you own → adjust that need's `"match"` words in `filament_needs.json` to words that appear in Spoolman's "<vendor> <filament name> <material> <colour name>".
- Register the incoming Bambu spools in Spoolman (Pumpkin Orange, Matte Dark Red, Matte Lilac Purple, Pink, Indigo Purple, Maroon Red, Jade White, Magenta, Yellow, Cyan, PETG White) with their weights.
- Commit tuned `filament_needs.json` back to the repo.

## 3. Before every print (owner / Damian)
```bash
python3 homelab/filament_check.py check <model> [--scale 1.25]     # e.g. dumbo-octopus, vampire-squid
```
`OK` / `SHORT` / `MISSING` per colour, with substitutes applied automatically. Exit code 1 if anything is short.
After slicing in Bambu Studio, replace that model's `est_g` with the slicer's per-filament grams (incl. flush) for accurate checks.
Models: `dumbo-octopus`, `vampire-squid`, `anglerfish`, `giant-isopod`, `scaly-foot-snail`, `olympus-mons-tile` (add more as they're designed).

## 4. Weekly stock report (cron, Sunday 17:00)
```bash
crontab -e
0 17 * * 0  cd /opt/thedeepfield-media && git pull -q && set -a && . homelab/.env && set +a && python3 homelab/filament_check.py report > homelab/last_report.txt 2>&1; python3 homelab/filament_check.py check-all >> homelab/last_report.txt 2>&1
```
Damian reads `homelab/last_report.txt` on Sunday evening and tells the owner what to reorder (and anything EMPTY/UNTRACKED to fix in Spoolman).
`last_report.txt` and `.env` are git-ignored. Don't commit them.

## Notes
- Everything stays on the home network. Spoolman is never exposed to the internet for this.
- Low threshold: `LOW_STOCK_G` env var or `low_stock_g` in the JSON (default 150 g).
