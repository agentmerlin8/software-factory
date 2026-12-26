# DSH-6 — Composite verification + a11y polish (final PROD-1 slice)

## Acceptance criteria
1. Composite contract against the REAL data server (server.py reading the
   factory repo): scope selector renders ABOVE all views; changing scope
   recomputes headline cards, per-story table AND trends from that subset
   only; selection persists across reload via 'factory-dash:prefs'. Proven
   by an end-to-end probe (real server + built app or dev proxy), not mocks
   alone; probe output committed as evidence.
2. Keyboard path: every interactive control (scope buttons, sort headers)
   is reachable and operable by keyboard alone in DOM order; the active
   scope button is identifiable without color (aria-pressed + visible
   focus ring in BOTH themes). Named tests simulate keyboard operation.
3. Error + empty states exercised end-to-end against the real server:
   (a) a source that fails to parse yields the per-source error state
   naming file + reason while other sources still render; (b) a scope with
   no story data yields the friendly empty state, never stale numbers or
   blank charts. When a data source fails or returns no data, the user
   sees the named error/empty state and no fabricated numbers.
4. Contrast: every text/foreground color used by the composite (including
   chart bars, labels, error and empty states) meets WCAG AA against its
   background in light AND dark themes. Verified by a COMPUTED audit
   (script or test that parses the CSS and calculates ratios), never
   eyeballed; audit output committed as evidence.
5. No regression: the full existing vitest suite stays green and untouched
   pre-existing tests are not modified to fit new behavior; new regressions
   live in a dedicated new test file.

## Manifest (files you may touch)
- src/App.tsx, src/App.test.tsx
- src/components/ScopeSelector.tsx, src/components/ScopeSelector.test.tsx
- src/components/StoryTable.tsx, src/components/StoryTable.test.tsx
- src/components/Trends.tsx, src/components/Trends.test.tsx
- src/index.css (ONLY rules an AC requires: focus ring / contrast fixes)
- src/composite.e2e.test.tsx (NEW — end-to-end composite probes)
- scripts/a11y-audit.mjs (NEW — computed contrast audit)
- evidence/ (NEW — probe + audit outputs)

## Design slice
- DSH-1..5 already built the composite (App.tsx wires ScopeSelector above
  HeadlineCards/StoryTable/Trends; prefs persist; stale-scope reconciles to
  ALL). This slice VERIFIES the composite end-to-end against the real
  server and closes any a11y gaps found — it is not a rebuild.
- Real-server probe: start `python3 server.py` (loopback 8765, reads
  ~/Work/software-factory), exercise scope change / error / empty paths
  through the actual HTTP endpoints (a temporarily corrupt fixture copy or
  an empty run dir under a scratch FACTORY_ROOT — never mutate the real
  factory state; the server is read-only by contract).
- Contrast audit: parse src/index.css custom properties per theme, compute
  WCAG relative-luminance ratios for every foreground/background pair the
  composite uses; fail below 4.5:1 text / 3:1 large-text-and-graphics.
- Keyboard: buttons are natively focusable — verify order, aria-pressed,
  :focus-visible ring in both themes; fix only what the probe proves broken.
- OC-17 sizing: target <=150 product+visual changed lines (hard cap 400);
  most of this slice is tests + evidence. CSS only for proven gaps.

## Named tests (must exist and pass)
- composite: scope change recomputes cards + table + trends together.
- composite: prefs persist across reload; stale saved scope falls back ALL.
- keyboard: scope + sort operable via keyboard; aria-pressed tracks state.
- failure: corrupt source -> named error state, other sources still render.
- empty: no-data scope -> empty state, no stale numbers, no NaN.
- contrast: computed AA audit passes both themes (script exit 0).

## Definition of done
- `npm run build` green; `npx vitest run` FULL suite green.
- Real-server probe + contrast audit outputs committed under evidence/.
- One commit on branch dsh-6. Do NOT merge; the human merges.