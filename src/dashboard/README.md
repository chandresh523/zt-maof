# Live Consensus Monitor — How It Works

This is a Plotly Dash dashboard for `consensus_log.json`, the output of the
companion simulation at `src/simulation/run_simulation.py`. It visualizes the
5-agent committee's per-tile votes under clean, green-spoofing, and
quantity-inflation conditions, and the resulting Fraudulently Mintable Value
(FMV).

## Why it "looks" live

The simulation writes one static `consensus_log.json` file per run — it does
not stream. To still give a convincing "live monitor" feel, the app polls the
JSON file on a timer (every 2 seconds by default) and, each tick, reveals a
few more of the logged tiles — a client-side replay of the log, not a canned
animation. If the underlying file's modification time changes (i.e. you
re-run the simulation while the dashboard is open), the replay automatically
resets to the beginning and picks up the new data.

## Controls

- **Pause / Play** — stops or resumes the automatic reveal. While paused,
  nothing changes until you press Play again or use the scrubber.
- **Restart** — resets the replay to tile 0, regardless of play/pause state.
- **Filter** — narrows every chart, KPI, and the live-feed table to one
  condition: All, Clean (no attack), Green-spoofing, or Quantity-inflation.
  This filters *what's displayed* among already-revealed tiles; it doesn't
  change how many tiles have been revealed.
- **Scrub** — drag the slider to jump directly to any point in the replay
  (0 to however many tiles exist in the log), instead of waiting for the
  auto-reveal to get there. Dragging the scrubber does not pause auto-play —
  press Pause first if you want to hold a specific position.
- **Click a point** in the "Per-Tile Consensus Outcomes" chart to open the
  detail panel below it, showing every committee agent's individual vote for
  that exact tile (architecture, input transform, seed, and predicted class),
  with the agent(s) that matched the consensus label highlighted in green and
  dissenting agents in red.

## What each panel shows

1. **KPI row** — tiles streamed so far (of the total in the log, respecting
   the current filter), the correlated-failure / attack-success rate (with a
   green-spoofing vs. quantity-inflation breakdown), and running totals of
   fraud dollars blocked vs. let through.
2. **Per-Tile Consensus Outcomes (scatter)** — one point per streamed tile:
   x = stream order, y = committee agreement fraction, color = outcome bucket
   (safe / inconclusive / fraud), a ring around the marker if that tile was
   attacked, and a dashed line at the quorum threshold.
3. **Cumulative Fraud Value (area chart)** — running totals of dollars the
   quorum safeguard blocked (green) vs. dollars actually let through as
   mintable (red), accumulated tile-by-tile.
4. **Tile detail panel** — populated on click; see Controls above.
5. **Live feed table** — the most recently revealed tiles in a plain table,
   color-coded by outcome.

## Data source and honesty notes

- The "300 tiles" you'll see referenced in KPIs/footers are **100 real,
  held-out EuroSAT test tiles × 3 conditions each** (clean, green-spoofing,
  quantity-inflation) — the same 100 satellite images run through the
  committee three times, not 300 distinct images.
- "Fraud $ blocked" is a **counterfactual**: what would have been minted on a
  given tile had the quorum safeguard not caught the attack, computed the
  same way the simulation prices a real claim. It is not a fabricated number.
- This dashboard always renders in a light theme — it does not follow your
  OS/browser dark-mode setting, so it looks the same for every viewer.

## Running it

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:8050/. The simulation must have already produced
`../simulation/output/consensus_log.json` (run
`python ../simulation/run_simulation.py` first if that file doesn't exist).
