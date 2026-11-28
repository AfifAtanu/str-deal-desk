# STR Search Deal Desk: fewer, better-fit deals per client

FastAPI + Postgres backend, Next.js (TypeScript, Tailwind, shadcn/ui) screen for acquisitions reps.

## Run it

```bash
docker compose up --build                    # Postgres (seeded from data/seed.sql) + API :8000 + UI :3000
docker compose exec backend python -m pytest # 32 tests
```

Without Docker, the API falls back to the JSON files in `data/`: `pip install -r backend/requirements.txt`, then `cd backend && uvicorn app.main:app --port 8000`, then `cd frontend && npm install && npm run dev`. To use Supabase, seed it with `psql "<connection string>" -f data/seed.sql` and set `DATABASE_URL` on the backend service.

## How recommendations work

1. **Deal math** (`finance.py`) is the brief's formulas, using each client's down payment and co-host fee.
2. **Hard rules** never bend: over budget (flexible = +10%), avoided market, too few bedrooms, doesn't pencil (low CoC < 3%; lifestyle clients need low cash flow >= 0). Every excluded deal is listed with the rule(s) it broke.
3. **Ranking**: `0.6 x focus + 0.4 x fit + learned adjustments` (lifestyle 0.25 / 0.75). *Focus* follows `main_focus`: CoC for cash flow, year-1 tax saving per cash dollar, market growth per cash dollar for appreciation, low-case cash flow for lifestyle. *Fit* covers market, trip style, wanted traits in the highlights, renovation appetite and turnkey. Each explanation line comes from a term that moved the score.
4. **A send list of 5**, not 45. Clients see ~13 deals before buying, so the point is fewer. The rest stay one tab away.
5. **Feedback** is stored, and the latest reaction per deal wins. A pass removes the deal, a like boosts similar ones, and comments teach the ranker ("too close to the neighbors" penalizes smaller lots, "price high for the size" penalizes high price per bedroom).

**The screen:** clients are flagged when they need attention (deadline, open questions, budget to check, undecided). Each deal card shows cash needed, a low/mid/high CoC bar, a match score, why it's listed (green helped, red held it back), cautions, a **copyable client note**, and one-click reactions with quick comments. After a reaction, a toast says what joined or left the send list. A **rep brief** on the right covers what to ask, what the client asked us, what their reactions reveal, and near misses.

## Part B: what would the best rep on the team notice?

Each idea is a small rule that cites its source sentence, reaction or number (`signals.py`, `partb.py`).

- **Stated vs revealed.** C-05 said "Smokies" but liked 3 of 3 homes on the water, in markets she never named. A reaction counts a trait if the deal shows it *or* the comment names it ("The dock sold us"). Revealed traits and markets get weighted up, and the rep sees it in plain words.
- **Must-haves and sourcing gaps.** "Water is a must" and "skiing above all" heavily penalize deals without that trait. If no eligible deal has it, analysts are told what to source *before* more deals are sent.
- **Drive time.** Home ("Brooklyn", "northern NJ", "Houston") and limits ("within three hours", "drive-to") come from notes and calls, and each market gets an estimated drive. The rep is warned when a client's own market list contradicts it (C-01 lists Blue Ridge and Florida but wants a drive from NJ).
- **Near misses with the lever.** One small fix is shown for deals just outside a rule: drop the movie theater (re-underwrite needed), an unbudgeted garage conversion, or "only the conservative case misses". It never suggests self-managing to someone who committed to a co-host.
- **Snooze, not reject.** "Bad timing this month" (C-02) is snoozed, with a prompt to re-send next quarter.
- **Variety.** "Every Smokies cabin looks the same" (C-05): repeat towns cost a little in the top 5, so each reaction teaches more.
- **Ask next.** Up to 5 questions, each with its reason: budget conflicts (C-03's range vs $500K), a countdown to C-13's 1031 deadline, lake-or-mountain for undecided C-12, revealed traits. Questions written in comments ("What would the hot tub add?") are shown as open asks.
- **Earlier text rules.** "Not interested in mountain cabins" excludes that setting. Party worries (C-09) exclude party-traveler markets. "Under about $320K" is a soft cap. Named towns map to markets ("Hunter and Windham" = Catskills, but not "owns one in Bradenton"). Undecided clients get 3 suggested markets with reasons.

**Why rules, not an LLM:** a rep must defend each pick to a client, so everything has to trace back to a sentence and a number. Rules are free, deterministic and testable. The value is in the business logic (must-haves, snoozes, near misses), which works unchanged if an LLM later does the text extraction. **LLM cost per client: $0.** An LLM extractor would cost about 1–2 cents per client.

## Data cleaning and assumptions

- **Towns:** spellings are normalized ("St. Augustine", "Mc Gaheysville"). "Lake Harmony" is in no market, so I mapped it to the Poconos.
- **Market words:** client wording is aliased ("Florida" = all FL markets, "Upstate NY" = Catskills + Finger Lakes). "Charlotte" and "Texas Hill Country" have no data and are shown to the rep, not silently dropped.
- **D-135:** it has no bedroom count. "5 after the office converts" means 4 today (conversion not budgeted), and it's flagged.
- **D-116 and D-126:** they are one house with two plans. Only the better-fitting plan is ranked, with the other shown as an alternate.
- **C-03's budget:** I use $500K (it matches their call) and flag the conflict with their stated range.
- **Preferences:** preferred markets are soft and avoided markets are hard. The budget is compared with total cash needed.
- **Reactions:** the latest reaction wins (C-15 changed her mind on D-101).
- **Drive times:** they are straight-line estimates, labeled as estimates.

## Questions for STR Search before v2

- **Thresholds:** how were the 3% pencil threshold and the 10% flex chosen?
- **Budget:** does it mean cash in or purchase price?
- **Revenue:** can analysts re-run revenue without an amenity, so near misses become real offers?
- **Availability:** which deals are still for sale?
- **Success metric:** how is "deals seen before buying" measured, so we can test whether this ranking lowers it?

## Next with more time

- **LLM extraction**, with an eval set built from the 20 calls and 69 comments.
- **Learned weights**, tuned on past reactions and purchases.
- **Real drive times** from a routing API.
- **Notes to clients**, sent from the portal.

## AI use and honest notes

- **AI use:** Claude Code wrote most of the code and tests with me. I caught it getting things wrong:
  - Its first Part B only *down-weighted* a setting the client had ruled out, so C-03 ("not interested in mountain cabins") still got Poconos deals at the top.
  - A test fixture meant to fail the 3% rule actually passed at 4.4%.
  - It counted "Fifteen minutes to the beach" as waterfront.
  - It suggested self-managing to clients with a co-host.
  - It estimated Houston to the Poconos at 32 hours of driving.
  - It read "Maybe? Not sure." as a client question.

  Each was caught by reading the output client by client or by a failing test, and most now have a test.
- **Verified:** `docker compose up --build` runs end to end. Postgres and the JSON fallback return identical rankings for all 15 clients, and the reaction flow was tested in the browser.
