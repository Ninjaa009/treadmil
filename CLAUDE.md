# Treadmill Control — notes for continuing development

Read this first in a new chat. It holds the decisions and context from the chat that built the app.

## What it is
- One-file web app (`index.html`) that controls an FTMS treadmill over Web Bluetooth, reads a Stryd footpod (power + speed) and a Polar H10 (HR + RR for DFA α1), plays workouts from intervals.icu and uploads the run back.
- Hosted on GitHub Pages: https://ninjaa009.github.io/treadmil/ — the user runs it in the **Bluefy** browser on **iPad (landscape)** and iPhone. Safari has no Web Bluetooth.
- UI language: Thai. Keep technical terms (Power, HR, CP, Stryd, DFA α1) in English.

## Workflow the user expects
- Make changes in `draft.html` first and send screenshots; promote to `index.html` only when the user says so ("ตัวหลักเลย"). After promoting, `draft.html` = `index.html`.
- Bump the version label in the `<h1>` on every release: `vYYYY.MM.DD` + letter (current: `v2026.12.25b` in `index.html`, `v2026.12.28b` in `draft.html`). The user checks this label to confirm the update loaded. Bluefy caches hard: tell them to add `?v=N` to the URL.
- Run the tests (below) before pushing, then commit and push to `main`.
- The intervals.icu API key is stored only in the device's localStorage (`tm-icu-key`). Never put a key in the repo.

## Athlete rules that shape the code
- Run power targets are % of CP only, never hard-coded watts. Stryd CP = 255 W (setting `S.cp`).
- Running zones follow Palladino (Stryd): Easy = 65–80 % CP (VT1 ≈ 75–80 %), domains 65 / 80 / 90 / 100 / 115 %.
- HR cap 144 applies only to free running and easy steps (target top ≤ Easy upper + 1 %), never to VO₂max / threshold / strides, with 60 s grace after a hard step (`capOn()`).
- HR cap hysteresis (`S.hys`, default 4 bpm, in settings): over the cap sets `capLatch` (`updCap` in the 1 s tick); it clears only at HR ≤ cap − hys. While held (`capHold()`) nothing speeds the belt up: auto trim, `applyAuto` on a new easy step, and the manual tap-to-set hint. Release says "เร่งได้" in manual mode.
- Belt stops stay stopped (`beltHalt`): safety key, console stop/pause, app STOP/Pause, or a belt that slows by itself clears `st.tgt` and every waiting speed command, and pauses an auto plan (`halt.held`, warning bar). Only a tap in the app (speed, plan play) sends a speed again. Anything async that sends a speed must compare `halt.n` from before its wait.
- DFA α1: 2-min window, box sizes 4–16, artifact filter (300–2000 ms, >20 % from the median of the last 5). VT1 = 0.75, VT2 = 0.5.

## Architecture (all inside one `<script>{ … }</script>` block)
- `S` settings → localStorage `tm-settings`. Calibration lives in `S.cal = {k, date, ts, pts:[{v: belt km/h, k: Stryd/belt}]}`; `kAt(v)` interpolates, `toTrue` / `toTm` convert.
- `st` live sensor state (`st.t[id]` = last-data timestamps for stale detection), `tm` treadmill control (FTMS control point queue `cpWrite`, `ensureCtl`, `setSpeed`, `startBelt`, speed lock `enforceSpeed`).
- Devices: `devs.cTm / cSt / cHr`; `setupTm / setupSt / setupHr` connect an already-picked device, `connectX` = picker + setup. `bindDrop` + `reconnect(id)` auto-reconnect with backoff; `sub()` binds a notification listener once per characteristic (prevents duplicate RR after reconnect). Remembered device ids in `tm-devs`, reconnected at load via `navigator.bluetooth.getDevices()` when available.
- Plan player `wk`: `loadPlan` (intervals.icu events, `resolve=true`, offline copy in `tm-plan`), `pick`, `flat`, `stepTgt` (applies `wk.adj` %), `goStep`, `wkTick`, `renderWk`, `drawPlan`, auto mode (`applyAuto`, `autoTrim`, learned W-per-km/h `rt.c`, lead time `nextSpeedUp`). Position saved in `tm-wk` for reload resume.
- Session `sess`: one point per second `{t, at, hr, a1, pw, pct, ss, sp, spd, dist, inc}`, laps `sess.laps` (one per plan step, pushed in `flashStart`), moving time `sess.mov`, power sums `sess.sw / sn`. Backup `tm-sess`, history in IndexedDB `treadmill/sessions`.
- Upload (draft): FIT from `buildFit`, because TCX cannot carry form metrics and intervals.icu has streams for them since Aug 2026; HTTP 400/415/422 falls back to TCX. `index.html` until promoted: TCX (`buildTcx` with one `<Lap>` per step, `lapSegs`) → POST `/api/v1/athlete/0/activities`, then PUT `trainer:true`.
- Stryd: no public upload API was found (Dec 2026), so `sendStryd(rec, box)` (history row, summary card) makes a FIT with `buildFit(pts, laps)`, hands it to the share sheet (`shareFile`) and shows the PowerCenter “Upload Run” steps. FIT, because Stryd's help lists it for most platforms. Only in `draft.html` until promoted.
- Stryd channels (draft): CPS power, RSC speed / distance / cadence (the pod counts one foot, so `onRsc` doubles it), battery, and Stryd's own notify characteristic `SX` (7e78aa19…, 20 bytes, first byte 0x32, once a second) → `onSx` → `st.dyn`. Stryd does not document it; the layout comes from QZ and aboya/Strava `docs/stryd.md`. **Never write to 7e78aa20**: its commands include erasing the pod's memory. `dynNow()` adds the ratios worked out here (`sl vr fpr duty`), `dynPt()` puts all of them on each session point (`cad sl gct vo vr fp fpr lss ilr duty air tmp hum alt sd`), `FORM` holds names / units / decimals. A pod remembered from an older version lacks permission for the new services until it is picked again (`st.sx==='no'`). Stryd Duo left / right balance (first byte 54) is not read.
- FIT form metrics: standard fields for cadence, stance time, vertical oscillation / ratio, step length; the rest as developer fields with the ids of Stryd's Garmin field.
- Tiles (draft): `S.tileView` shows them instead of the charts, `S.tiles` = ids in order, `S.tileW` = wide ones, registry `TILES`; to add a metric add one entry there. `buildTiles` lays out (no holes), `renderTiles` runs in the 1 s tick.
- Summary: `analyze(rec)` → per-step table, time in zone, Pa:HR decoupling, `vtFit` (α1 paired with mean power/HR of its own 2-min window, linear fit, VT1 at α1 0.75) → `renderSummary`, `drawVt`.
- VO₂max: `VO2` between the `>>> vo2.js` / `<<< vo2.js` markers is an exact copy of `vo2.js` in `Ninjaa009/Virtualride` — change it there first, then copy. The log (`vo2_log`) and HRmax / resting HR / weight (`vo2_cfg`) in localStorage are shared with Virtualride (same origin). Entries store 2-min blocks `[VO₂ cost, HR, minute]`, so changing HRmax recalculates all history. App side: `vo2Rec(rec)` (called from `renderSummary` and once over saved sessions), `vo2Local()` (sessions saved on this device), `renderVo2()` (card in ประวัติ). Opening the card runs `VO2.sync` by itself (at most every 10 min, `vo2_sync`): HRmax / weight from the intervals.icu sport settings, resting HR = 1-year median of wellness (a watch change must not bend the curve), then only new sessions. Values typed in the app go to `vo2_cfg.own` and win until "กลับไปใช้ค่าจาก intervals.icu". Local session files are kept as a backup on purpose.
- Views: `view('run' | 'setup' | 'hist')`, sections tagged `data-v`. **Do not use `data-v` for anything else** (it hides elements). Checklist `renderCheck`, device warnings `renderWarn`, voice `say()` / `stepSpeech` / `cueTick`, screen lock `setLock`, hold-to-confirm on any `[data-hold]` button.
- `sw.js`: network-first shell, cache-first fonts, never caches intervals.icu. Probably inactive inside Bluefy (WKWebView).

## Design system ("lab instrument")
- Tokens in `:root` (light) and `prefers-color-scheme: dark`. Cobalt `--acc` = target / current step only; red only for HR and STOP; grey ramp `--z0…--z5` for intensity in the plan chart and zone bars.
- Fonts: Geist (tabular numerals, weight 300 for big readouts) + Anuphan for Thai.
- Motion only answers an action: press-spring + ripple, countdown punch + draining ring, step wipe, value bump, edge flash on Start/STOP. Respect `prefers-reduced-motion`.
- iPad landscape (≥900 px): two columns, Start/Pause/STOP bar fixed under the left column (`placeBar`), everything must fit 1180×820 without scrolling.

## Tests (simulated hardware, fake clock)
```
pip install playwright && playwright install chromium
python3 tests/run_test.py   # full iPad session: connect, drops + reconnect, stale HR, adjust, lock, 19-min ramp, summary, upload, hold-delete
python3 tests/test2.py      # phone: reload resume, remembered devices, offline plan, multi-speed calibration
python3 tests/test3.py      # manual-mode tap-to-set speed suggestion
python3 tests/test4.py      # HR cap hysteresis: slow over cap, hold between cap−hys and cap, speed up below
```
`python3 tests/test6.py`: belt safety: stops from the key, console, app and during a lost link never bring the old speed back.
`python3 tests/test5.py`: VO₂max on a synthetic athlete with a known value, automatic update, offline, own values, shared log (~4 min).
`python3 tests/test7.py`: Stryd FIT file decoded and checked (needs `pip install fitdecode`; until promoted run with `TM_FILE=draft.html`).
`python3 tests/test8.py`: Stryd form metrics end to end (packet, storage, FIT, TCX fallback, missing permission) and the tiles page; same needs as test7.

Tests load `index.html`; set `TM_FILE=draft.html` to test the draft. `SIM.hrFix` pins HR. test2's reload check is occasionally flaky — rerun before suspecting a change.
`tests/sim.js` fakes the treadmill, Stryd, H10 (RR whitens with intensity so α1 falls), intervals.icu and speech. Screenshots go to `tests/out/` (git-ignored).

## Not yet verified on real hardware
- Auto-reconnect and `getDevices()` in Bluefy, Thai speech voice, service worker in Bluefy, share sheet for the FIT file in Bluefy, PowerCenter accepting the FIT, Stryd form metrics through Bluefy, intervals.icu reading them from the uploaded FIT.

## Backlog the user has seen
- Built-in ramp-test workout for VT1, VT1 trend across sessions, auto screen lock when a plan starts.
