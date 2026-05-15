<img width="1496" height="811" alt="Screenshot 2026-05-15 at 5 18 03 PM" src="https://github.com/user-attachments/assets/6dd2748b-55e1-400f-bf75-c4d7cd02f39c" />


# rankingviz_grounded_v2

**Grounded ranking-explainability prototype** — chain-walk attribution, the Rank Impact Score, and LLM-generated merchant narratives, packaged as two double-clickable HTML apps plus a small local Codex bridge.

---

## What this project is

When a Coveo Listing Page Optimizer (LPO) re-ranks a category page, the merchandiser is left with one question:

> *"Why is this product where it is — and how do I move the lever to change it?"*

The technical answer involves a non-linear ranker with several signals being combined. The merchandiser's answer cannot. They think in **products, positions, and levers** — not in scores, weights, attribution, or model internals.

This repo is the working prototype that came out of an internal investigation into how to bridge that gap. It contains:

1. **Two browser apps** that take a ranking-model trace and turn it into something a merchandiser can read.
2. **A reference implementation** of the Rank Impact Score (RIS), the position-weighted, log-proportional measure that summarises a factor's effect on a single product.
3. **A small LLM bridge** that converts raw rank movement into a 3–5 sentence merchant-friendly narrative for the cases that don't fit a single number — pairwise gaps between two products, or a single product's full journey from bestseller-baseline to LPO.

The investigation pivoted away from classical post-hoc ablation (train one full model, then remove signals one at a time) and toward **chain-walk attribution** (train a sequence of models, each adding one factor on top of the previous). The two approaches sound similar but give very different per-factor numbers, especially with non-linear rankers. The whole repo is built around the chain-walk view.

---

## Who this is for

- **Applied scientists** who need to see the chain-walk methodology applied end-to-end on real data, and who want a reference implementation of RIS and a working example of the per-factor narrative.
- **Product managers and merchandisers** who want to know what the explainability surface *feels like* to use before we commit to building it in the product.
- **Anyone reviewing the discovery memo** who wants to play with the artifacts side-by-side with the document.

---

## The two apps

### `apps/rankings_viewer.html` — the raw matrix

A standalone interactive table of every product × every ranking strategy in the dataset (≈1,200 rows × 12 columns: Item, image, eight ranking strategies, PLP URL, and the `Top100From` source). Includes filtering by PLP and source, free-text Item search, a log-scaled green→red heat overlay on the rank cells, and sortable columns with a sticky header.

This is the "look at the raw data" tool. It exists so anyone reviewing the methodology can verify what the model actually produced before any explainability layer is applied. It is **not** the merchandiser surface.

Open by double-clicking; everything works offline.

### `apps/scorecard.html` — the explainability prototype

The merchandiser-facing prototype. Two top-level tabs:

#### **Tab 1 — Scorecard** *(one product at a time)*

Answers *"Why is this product ranked where it is on this page?"* in three layers:

- **Header card** — product image, item code, current LPO rank ("#3 / 184"), bestseller-baseline vs LPO comparison.
- **Top-driver banner** — calls out the single factor with the largest RIS magnitude for this product *on this page*, with the rank movement at its chain step. Picked dynamically per product, never hardcoded.
- **"What the model is doing"** — three factor cards (Popularity, Trendiness, Engagement), each with a RIS-derived qualitative label (*Clearly lifts*, *Mildly lifts*, *Minimally lifts*, or symmetric *drags*) and a one-line narration of the factor's chain step ("Popularity moves this product from rank 39 to rank 30 (+9 ranks)"). Hovering a factor pill shows its plain-English definition.
- **Sidebar SUMMARY card** — `TOP LIFT` / `TOP DRAG` shown *relative to the page average*, not in absolute RIS terms. A factor can be positive for the product in isolation but still a relative drag if it lifts competitors more.
- **Sidebar product list** — every other product on the same PLP, clickable.
- **Legend** — collapsible "How to read these labels" panel that spells out the RIS thresholds and the position-weighting intuition.
- **Merchandising rules placeholder** — currently shows "No merchandising rules apply" because the dataset has none.

#### **Tab 2 — Compare** *(two products, or one product's journey)*

Answers questions that *can't* be reduced to a single number per factor:

- **Pairwise mode (A vs B)** — *"Why is Product A ranked above Product B?"* Two indigo / purple product cards with embedded pickers; the dark **PAIRWISE NARRATIVE** card below renders a 3–5 sentence answer from an LLM, in a `headline + journey shape + Bottom line:` structure.
- **Trajectory mode (Bestseller → LPO, one product)** — *"Why did this product move from bestseller rank X to LPO rank Y?"* Same dark narrative card, different system prompt, walks through the chain step-by-step.

The narrative card uses a serif headline, vivid verbs in the body (*neck-and-neck, jumped, rocketed, slipped, late swing, lever doing the work*), and an explicit counterfactual coda (*"Without it, Product B would be winning."*). The styling is intentional — a paragraph of merchant-speak, not a report.

Narratives are cached in `localStorage` keyed by `(plp, mode, items, prompt version)`. Switching back to a previously-generated combination is instant.

---

## The mental model — what every user has to internalize

Both apps are designed around the same mental model. Without it, even the best output can be misread. The model has six load-bearing pieces:

1. **Rank is a competitive position, not a score the product earned.** It is the position the product landed in given everything else on the page. Score is an internal artifact and must never be exposed.

2. **A factor does not have a fixed effect.** The same factor can help one product and hurt another on the same page. Never describe a factor as universally "good" or "bad" — always anchor it to *this product on this PLP*.

3. **A factor can hurt a product's competitive position even when the product has strong signals in that factor.** When a factor drags a product's rank, it almost always means the factor lifted competitors more, not that the product "lacks" the factor.

4. **Movements near rank 1 dwarf equivalent movements deep in the list.** A swap between rank 2 and rank 5 is a major event; a movement between rank 2,000 and rank 2,005 is irrelevant. The Position Weight in RIS encodes this; every user-facing label inherits it.

5. **Proportional shift matters, not raw delta.** A move from rank 2 to rank 20 (10×) is the same disruption as a move from 20 to 200. The Change Weight in RIS uses a log-ratio for this reason.

6. **Chain-walk is order-dependent.** Trendiness's measured effect is conditional on Popularity having already been applied. The chain order — Popularity → Trendiness → Engagement — matches the conceptual hierarchy of the signals (broad historical interest → recent momentum → on-page action). Reordering would yield different per-factor numbers.

The Scorecard surfaces these through the qualitative labels and the legend; the Compare narratives encode them in the system prompt so the LLM never violates them.

---

## How chain-walk attribution works, in one paragraph

Classical ablation would train one full model with every signal, then re-rank with one signal removed at a time. That requires 2ⁿ training runs for n factors and assumes the model behaves linearly enough for "remove one signal" to be meaningful. Chain-walk replaces this with **n+1 training runs, each adding one signal on top of the previous**, giving every product a four-state journey:

```
Bestseller baseline   →  +Popularity  →  +Popularity +Trendiness  →  +Popularity +Trendiness +Engagement
       (no factors)         (P)               (P+T)                          (P+T+E = LPO)
```

Each factor's marginal effect is the rank movement at *its specific step*. Popularity's effect is Base → +P; Trendiness's is +P → +P+T; Engagement's is +P+T → +P+T+E. The result is a per-product, per-factor *marginal rank impact* — interpretable without assuming linearity, and ordered in a way that matches how a merchandiser thinks about signal hierarchy.

Order-dependence is acknowledged and intentional: this is not a Shapley-style symmetric attribution.

## The Rank Impact Score (RIS), in one paragraph

Raw rank deltas aren't comparable across positions or products. A 5 → 1 move and a 2,005 → 2,001 move are both "−4 ranks" but they are not equally meaningful. RIS is the bounded summary we layer on top of every chain-walk delta:

```
direction       = sign(rank_with_less_signals − rank_with_more_signals)
position_weight = exp(−ln2 · (min(...) − 1) / position_half_life)         # default 100
change_weight   = 1 − exp(−ln2 · |log(rank_less / rank_more)| / log(change_half_life))   # default 100
RIS             = direction × position_weight × change_weight             ∈ (−1, +1)
```

Positive = the factor helped this product's competitive position. The Scorecard maps `|RIS|` to four qualitative buckets: *Clearly* > 0.3, *Mildly* > 0.1, *Minimally* > 0, *No meaningful impact* when ranks are exactly equal at that step. See `scripts/ris.py` for the NumPy reference implementation.

---

## Architecture

```
                  ┌────────────────────────┐
                  │  apps/scorecard.html   │   double-click; ~250 KB, self-contained
                  │  apps/rankings_…html   │   double-click; ~300 KB, self-contained
                  └──────────┬─────────────┘
                             │ Compare tab only:
                             │ fetch(POST /explain)
                             ▼
                  ┌────────────────────────┐
                  │  bridge/codex_…mjs     │   node bridge/codex_bridge.mjs
                  │  HTTP @ localhost:8787 │
                  └──────────┬─────────────┘
                             │ JSON-RPC 2.0 over stdio
                             ▼
                  ┌────────────────────────┐
                  │  codex app-server      │   spawned subprocess; requires
                  │  (OpenAI Codex CLI)    │   `codex login` once
                  └────────────────────────┘
```

Both browser apps inline the dataset (`data/rankings.json`) at build time, so they work offline by double-click. The bridge is only required for the **Compare** tab, which generates LLM narratives one at a time.

---

## File layout

```
README.md                  This file.
.gitignore                 macOS / Python / Node / log noise.

apps/
  rankings_viewer.html     Standalone table viewer. Open by double-click.
  scorecard.html           Scorecard + Compare tabs. Open by double-click.

bridge/
  codex_bridge.mjs         Node ESM, ~150 lines, no npm deps. Spawns
                           codex app-server, exposes POST /explain on :8787.
  README.md                Bridge prerequisites + troubleshooting.

data/
  rankings.json            Source data (column-oriented pandas dump, ~375 KB).
                           Shape: { "Item": { "0": "...", "1": "...", ... },
                                    "IMAGE_URL": {...}, "Baseline": {...},
                                    "Popularity": {...}, "Trendiness": {...},
                                    "Engagement": {...},
                                    "Popularity+Trendiness": {...},
                                    "Popularity+Engagement": {...},
                                    "Trendiness+Engagement": {...},
                                    "Popularity+Trendiness+Engagement": {...},
                                    "PLP": {...}, "Top100From": {...} }
                           12 columns × ~1,200 rows.

scripts/
  ris.py                   Rank Impact Score reference implementation.
                           Pure NumPy; vectorised over arrays.
  build_scorecard.py       Regenerates apps/scorecard.html from
                           data/rankings.json + scorecard.template.html.
  build_viewer.py          Regenerates apps/rankings_viewer.html similarly.
  scorecard.template.html  scorecard HTML with __DATA__ placeholder.
  viewer.template.html     viewer HTML with __DATA__ placeholder.
```

---

## Quick start

### Run the apps

```bash
open apps/rankings_viewer.html        # raw matrix
open apps/scorecard.html              # scorecard + compare
```

The Scorecard tab is fully offline. The Compare tab needs the bridge:

```bash
npm install -g @openai/codex          # one-time
codex login                           # one-time; opens browser
node bridge/codex_bridge.mjs          # every session
```

Once the bridge prints `Bridge listening on http://localhost:8787/explain`, switch to the **Compare** tab in `scorecard.html`, pick two products (or one, in Trajectory mode), click **Generate ✦**.

### Regenerate the apps from new data

If you swap `data/rankings.json` for a freshly exported dump in the same shape:

```bash
python3 scripts/build_scorecard.py
python3 scripts/build_viewer.py
```

Both scripts inline the JSON into their respective template and overwrite `apps/*.html`. The current `data/rankings.json` was sourced from an LPO experiment dump.

### Verify the RIS implementation

```python
from scripts.ris import rank_impact_score
rank_impact_score(rank_with_more_signals=10, rank_with_less_signals=90)
# → ~0.34, positive (the signal helped this product climb from 90 to 10)
```

---

## How the Compare-tab narrative is generated

For each pairwise request, the browser POSTs to the bridge:

```json
{
  "systemPrompt": "<the full chain-walk pairwise prompt — v1.4>",
  "dataBlock":   "PLP: https://www.xxxlutz.de/-c11c1\nNo merchandising rules ...\n\n                                      Product A             Product B\nItem                                  007606048653          003396018552\nBestseller baseline rank              807                   1267\nRank after +Popularity                101                   99\nRank after +Popularity +Trendiness    90                    10\nRank after +P +T +Engagement (LPO)    10                    11"
}
```

The bridge spawns an ephemeral Codex thread, hands the system prompt to `developerInstructions`, sends the data block as the user input, listens for the `agentMessage` items, returns the accumulated text. The browser splits the response into a serif headline (first sentence) and body paragraphs.

The system prompt itself encodes the mental model above and explicitly bans technical vocabulary ("score", "ablation", "signal", "weight", "attribution"), forces a `Bottom line:` counterfactual coda, and gives the model a gold-standard example to match for tone (vivid verbs, ranks in parentheses, two short paragraphs).

There are two prompts:
- **Pairwise** — answers *"Which factor created the gap between A and B?"*
- **Trajectory** — answers *"Which factor was responsible for this single product's journey from bestseller to LPO?"*

Both live as JS template strings in `scripts/scorecard.template.html`. To iterate, edit there, bump the version in the cache key (so old narratives don't replay), and run `python3 scripts/build_scorecard.py`.

---

## Methodology evolution & what's *not* here

- The earlier prototype used **classical post-hoc ablation** (train one model, ablate signals after the fact). This repo represents the **chain-walk** pivot. The two approaches are *not* interchangeable; the per-factor numbers differ. See the discovery memo for the full reasoning.
- Freshness was a fourth factor in earlier iterations. The current dataset has only Popularity, Trendiness, Engagement. The scorecard, prompts, and visual design are all P/T/E only.
- The dataset has no merchandising rules. Both the scorecard and the LLM prompts include "No merchandising rules currently active" as a hardcoded fact so the LLM doesn't invent any. When rule data is wired in, the prompts and the rules-card placeholder need to be updated together.
- The data is order-fixed: chain is Popularity → Trendiness → Engagement. Re-ordering would yield different RIS values; this is acknowledged in the methodology, not papered over.

## Roadmap / known limitations

- **No production wiring.** The apps load static JSON dumps. To integrate with live LPO data, replace `data/rankings.json` with the right export and re-run the build scripts (or change the apps to fetch at runtime).
- **No product names or prices.** The dataset only has item codes. The scorecard uses the item code as the product "name" in serif type, and the Compare cards show `€—` where a price would go.
- **The Codex bridge is single-process, single-model.** Default model is `gpt-5.3-codex`; override via `CODEX_MODEL=...`. No streaming-to-UI yet — the browser waits for the full response.
- **Caching is keyed by prompt version** (`v1.4` at time of writing). Changing the prompt without bumping the version will return stale narratives from `localStorage`.

---

## License

Internal exploration repository. No license assigned — assume "all rights reserved" unless otherwise discussed.
