---
type: design-note
status: "FOR PRODUCT OWNER"
decided_on: 2026-12-12
---

# The plan's done check: the card's green, darkened to 3:1

**For the product owner.** The approved card (`neocloud-apps/design/2026-12-03-migration-review/08-agents.png`) draws a finished plan step's check in the iOS system green, `#34C759`. The web build draws it in `#1EA234` instead, the nearest colour to the card's green that reaches the 3:1 contrast WCAG 2.2 requires for a meaningful graphic (1.4.11, non-text contrast). Please confirm this exception, or choose another green that meets 3:1.

## Measurements

The check is a filled circle on the plan card, which is drawn in the canvas fill `#F2F2F7` on the white transcript. Its colour alone tells a done step from one still to do, so the circle needs 3:1 against the card.

| Colour | On the plan card `#F2F2F7` | On white | Note |
| --- | --- | --- | --- |
| Card `#34C759` (iOS green) | 1.99:1 | 2.22:1 | Fails 3:1 |
| Fleet `--fleet-green` `#006B50` (the build reviewed on 12 December) | 5.85:1 | 6.52:1 | Passes, but is a different, much darker green from the card's |
| **Chosen `#1EA234`** | **3.00:1** | 3.35:1 | Passes; the nearest passing colour to `#34C759` |
| Dark appearance: `#30D158` (iOS dark green) on the dark plan card `#1C1C22` | 8.39:1 | — | The card has no dark appearance; the system's dark green already passes |

**How it was chosen.** Every sRGB colour that reaches 3:1 on `#F2F2F7` was compared with `#34C759` by its distance in OKLab, a perceptual colour space; `#1EA234` was the closest (ΔE 0.108). Ratios use the WCAG relative-luminance formula. The check's white tick, where the circle is cut away, shows the card's fill, so the tick against the green is the same 3.00:1.

## Where it is set

The colour is the Kit chat recipe's `--ui-chat-step-done` hook, set once in `src/style.css` as `light-dark(#1ea234, #30d158)`. The shared `--fleet-green` is unchanged, so other apps' green states are unaffected. The browser suite (`chat_card` in `tests/browser/check_agents.py`) checks the colour in both appearances.

## Related

- Review finding A5 in the independent UX conformance review of 12 December 2026.
- Design: [Agents window](001-agents-window.md)
- Decision: [Long content stays inside its box](../decisions/013-long-content-stays-inside-its-box.md) (the plan card on the canvas fill)
