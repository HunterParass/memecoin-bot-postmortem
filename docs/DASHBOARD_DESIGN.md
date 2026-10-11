# Dashboard design brief (Oct 11)

The brief for `memebot dashboard` (Ideas #305), written before any code. The aim: a page that looks like
an instrument built for this one bot, not a template. Research behind it is listed at the end.

## What makes a page look AI-made (and what we do instead)

The common tells, from design critiques of AI-generated sites, and our rule for each:

| Tell | Our rule |
|---|---|
| Purple/indigo gradients, gradient text, glowing orbs, neon on dark | No gradients, no glow. One accent colour (blue) for our bot's own price line; green/red only for gains and losses |
| Inter or Geist for everything, one weight | The computer's own UI font (Segoe UI on Windows, San Francisco on a phone): no web fonts, works offline. A monospace face only where columns of text must line up (times, coin addresses) |
| Rows of three identical rounded cards, cards inside cards | No card grid. Sections are separated by space and 1px lines. Corners 3px at most |
| Hero metric: one giant number over a tiny label | Numbers sit in a status bar and a short list of "the numbers that decide", at reading size |
| Icon in a rounded tile above every heading, emoji, pill badges | No icons except the few that carry meaning (the buy and sale markers, up and down arrows next to signed numbers) |
| Pulsing "live" dot, bouncing buttons, marquee | No decorative motion. "Bot seen 3 s ago" as text. The only things that move are the data and the countdowns |
| Thick border plus wide soft shadow, glassmorphism | No shadows, no blur. A hairline where a boundary is needed |
| Slogans, superlatives, em-dashes | Plain labels in the bot's own words: "sold into the buyback 300 s after graduation" |

## Character

A telemetry screen for one strategy: dense, quiet, exact. Closer to a train timetable or a race engineer's
screen than to a startup landing page. Data is the only loud thing on the page (Tufte's data-ink idea: most of
the ink should be data).

## The signature element: one lane per coin

Every BOOST trade is the same story: the coin climbs, our bot buys at ~0.89x of the graduation price, the coin
graduates, pump.fun's buyback agent buys every 12 s, our bot sells at the 30 s check or 300 s after graduation.
Each open coin gets a horizontal lane that tells that story:

- x: time since our buy, the same scale on every lane (small multiples: lanes compare at a glance)
- y: price as a multiple of the graduation price, the same scale on every lane; faint lines at 1.0x (graduation)
  and 1.1x (the hybrid's hold bar)
- a marker where we bought (and its price), a rule where the coin graduated, ticks at the 30 s check and the
  300 s sale, a dot at the latest price with the current result next to it
- beside the lane: the coin, how long we've held it, its stage ("on the curve", "graduated 41 s ago"), what
  happens next ("30 s check in 12 s", "sells in 3:41") and links to pump.fun, DexScreener and Solscan

Closed trades keep a small version of their lane (a sparkline with the buy and the sale marked) in the table.

## Layout

(v2, Oct 11: five tabs, Live / Trades / Results / Insights / Settings, as plain text links with the chosen one
underlined; the status line stays on top. Times in the viewer's own time zone. Below is the v1 layout, which the Live
and Results tabs keep.)

One page, no tabs. Desktop: a status bar across the top; a wide main column (open lanes, then closed trades);
a narrow side column (the numbers that decide, the equity line, the daily results, the activity feed). Phone:
the same blocks in one column, open lanes first.

The side column leads with the numbers the decision rests on (result since the start with the vault and top-ups
counted right, the graduation share against break-even, the real-money check, the trade size our trades
support): one trade says nothing; weeks of them do.

## Colour, type, charts

- Surfaces and inks from the data-visualisation reference palette (validated light and dark steps), dark by
  default, light when the computer asks for it
- Gains and losses: green and red text, always with a sign and an arrow, never colour alone
- Numbers in columns use tabular figures so digits line up as they change; standalone numbers don't
- Charts: 2px lines, 1px solid gridlines one step off the surface, an 8px end dot with a ring in the surface
  colour, labels in text colours (never in the line's colour), a hover readout on every chart, and a table under
  each chart for exact values
- Updates: the live data every 2 s, the slower numbers every 30 s; the page keeps showing the last data while it
  refreshes (no flashing placeholders)

## Safety

Read-only by construction: it opens the journal read-only, serves only GET requests, holds no keys, and has no
button that trades. It listens on this computer only unless started with `--lan`. Coin names come from strangers
on pump.fun, so the page never inserts them as HTML (text only), and a strict content-security policy blocks any
script that isn't ours.

## Research

- What reads as AI-made: [impeccable.style, "The visible tells of AI design"](https://impeccable.style/slop),
  [925 Studios, "AI slop fonts and gradients"](https://www.925studios.co/blog/ai-slop-design-tells),
  [noqta, "AI design slop: overused UI patterns"](https://noqta.tn/en/blog/ai-design-slop-overused-ui-patterns-fix-2026),
  [Kosta Canatselis, "Spot the slop"](https://world.hey.com/kostac/spot-the-slop-a-ui-designer-s-guide-to-fixing-ai-defaults-4c448c9c)
- Density for expert screens: [Matthew Strom, "UI density"](https://mattstromawn.com/writing/ui-density/),
  [Bloomberg UX, "Consistency"](https://www.bloomberg.com/ux/2020/08/11/consistency-more-than-just-a-buzzword/)
- Charts: Tufte's data-ink ratio, sparklines and small multiples
  ([IEEE Spectrum, "Tufteisms"](https://spectrum.ieee.org/tufteisms))
- Numbers: [Smashing Magazine, typefaces for fintech products](https://smashingmagazine.com/2023/10/choose-typefaces-fintech-products-best-practices-guide-part2)
  (tabular figures for live numbers)
- Colour beyond red/green: [NHS Scotland status palette](https://www.turasdesignsystem.nhs.scot/design/data-visualisation/status-palette/),
  [Cisco Meraki status colours](https://documentation.meraki.com/Platform_Management/Dashboard_Administration/Troubleshooting_and_Support/Troubleshooting/Updated_status_colors)
  (never colour alone: signs, arrows, labels)
- Memecoin terminals for the domain conventions (Photon's chart-first layout, Axiom's dense panels):
  [MadeOnSol comparisons](https://madeonsol.com/blog/photon-vs-axiom-solana-trading-terminal)
