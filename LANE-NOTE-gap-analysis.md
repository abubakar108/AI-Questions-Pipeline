# Lane note: AI reach test v3.1 (gap analysis) and v3.2 (reliability fixes)

**From:** AbuBakar · **Date:** 7 Dec 2026 · **For:** Leo (review), Faisal (FYI) · **Status:** ready for review, not live

Both versions are in the same `ai_reach_test.py` diff, so please review them together. v3.1 is first; v3.2 is under [Part 2](#part-2-v32-reliability-fixes).

# Part 1: v3.1, gap analysis

## What it does
After each AI reach test run, `analysis.py` reads that run's results CSV and writes `<results>-analysis.xlsx` beside it, with four tabs:
- **Summary:** named-of-N per platform, split into Win, Named but buried, Cited only, Gap.
- **Actions:** fixes ranked by how many missed answers each one covers.
- **Analysis:** every answer, with why BilNow lost it and what to do.
- **Competitors:** who wins where BilNow is missing, and how they win.

It's rule-based. Each domain an answer cites is sorted into a type (directory, third-party article, competitor or vendor site, forum, bilnow.com, or no sources), and each type maps to a reason and a fix (Listing, Pitch, Page, Reply, Watch). There's no AI call and nothing is sent anywhere.

## Inputs → outputs
- **In:** `results/ai-reach-*.csv` (the run's own output) and `firms.txt`. The data is public AI answers and domain names only (class A/B). There are no client names and no patient data.
- **Out:** `results/<file>-analysis.xlsx`. Without openpyxl, it writes `-analysis-*.csv` instead.

## Changes
| File | Change |
|---|---|
| `analysis.py` | New |
| `test_analysis.py` | New: 8 tests on synthetic rows |
| `ai_reach_test.py` | `run_analysis()` is called after the notes in both the parallel and the single-process paths. It's wrapped in try/except, so if the analysis fails, the run still ends normally and logs how to re-run it. Not my change: the GOOGLE_OWN domain list was edited before this work and is in the same diff |
| `setup_and_run.bat` | Now also installs `openpyxl` |
| `README.md`, `README.txt` | New gap analysis section; schedule shown as paused |

**Schedule:** the Task Scheduler task "BilNow AI Reach Test" was **Disabled** on 7 Dec 2026 at the holder's request, while the question bank grows. It wasn't deleted.

## How to run / test
```powershell
python -m unittest test_analysis -v
python analysis.py results/ai-reach-test-30nov.csv
```
- Tests: 8 of 8 pass [VERIFIED 7 Dec 2026].
- It ran on the real 24 Nov and 30 Nov results files. 30 Nov gave 38 actions: 26 Pitch, 9 Page, 3 Listing.

## Time saved per run
About 45–60 minutes a run, **estimated** [UNPROVEN until timed]. That's the time it took to read through the gaps CSV and the evidence by hand to work out why each answer was lost and which sites to target. The analysis itself runs in under 2 seconds.

## Limits / review asks
- The site types come from fixed lists and keywords. Some vendor blogs may be marked as articles, so some Pitch rows may really be competitors. Every action is a lead, not a verdict, and must be checked against the evidence HTML.
- Every action that's public or speaks for BilNow carries a "Needs a go from" column (Faisal). The script never sends anything.
- `openpyxl` 3.1.5 was installed into the user Python 3.12 on this laptop.

`2026-12-07T15:00Z ai-reach-gap-analysis: queued built + tested on synthetic and 2 real runs | reason: awaiting Leo review | next: ADOPT/FIX FIRST/REJECT | blocker: none`

---

# Part 2: v3.2, reliability fixes

## What it does
The 7 Dec core run showed five ways rows were lost or miscounted. v3.2 fixes each one inside `ai_reach_test.py`. The question sets, the CSV columns and the "named" rule are unchanged.

| Problem seen on 7 Dec | Fix |
|---|---|
| Rows left "not readable" after one bad moment (a slow page, a closed window) | **Retry passes.** After the first pass, each platform waits 90 s, opens a fresh window and asks only its missing rows again, up to 2 extra passes (`RETRY_PASSES`, `RETRY_COOLDOWN_S`). Platforms that always need a sign-in are never retried |
| A double-clicked run started while another was going; both used the same profiles and results file | **Run lock.** A run writes `results/.run.lock` (process id and start time). A second run logs "Another AI reach test is already running" and stops. A lock whose process has ended is replaced |
| Gemini replied "Couldn't generate content" or cleared the page, then the script waited 3 minutes on a blank page | **Gemini retry.** An error text, or the typed question vanishing, counts as a platform failure. The question is asked again in a fresh tab, up to 2 times, then recorded "not readable (the platform failed to answer after N tries)" |
| Logged-out Perplexity hit its free-use limit and replied "Sign up and repeat your request". That reply could be read as an answer without BilNow | **Perplexity limit.** That reply, and an empty home page, are recorded **not readable**, never "not named". The wait at its wall is 15 s, not 3 min, since nobody should sign in. Questions are now 40–75 s apart |
| Copilot fitted answers to the PC's location ("practices in Punjab, Pakistan") | **Copilot as a US visitor.** US market in the address (`mkt=en-US&cc=US`), New York time zone and location for the window, Bing cookies cleared before each question. An answer that still mentions Pakistan gets the note "answer mentions the PC's location (Pakistan), not a US view (indicative)" |

Also in the diff, not part of this work: `GOOGLE_OWN` now also lists `gemini.google`, `gemini.google.com`, `g.co`, `goo.gl` and `support.google.com`, so Google's own links aren't counted as cited domains.

## Inputs → outputs
No change. Same question files, `firms.txt` and outputs as v3.1. Data is public AI answers and domain names only (class A/B).

## How to run / test
```powershell
python -m py_compile ai_reach_test.py analysis.py
python -m unittest test_analysis -v
run_ALL_core_12.bat
```
- Syntax check passes; the 8 analysis tests pass [VERIFIED 7 Dec 2026].
- From the 7 Dec live run (`results/run-log.txt`, `ai-reach-test-7dec.csv`):
  - Retry passes ran: Perplexity pass 2 and pass 3 re-asked its 7 missing rows [VERIFIED 7 Dec 2026]. They stayed behind the sign-in wall, so the limit is per connection and lasts longer than the retry window.
  - Run lock stopped a second run at 21:17 PKT [VERIFIED 7 Dec 2026].
  - Perplexity: 7 of 12 rows recorded not readable, none counted as "not named" [VERIFIED 7 Dec 2026].
  - Copilot: 12 of 12 read; 4 rows carry the location note [VERIFIED 7 Dec 2026].
  - Gemini: 12 of 12 read. The retry path didn't trigger in this run [UNPROVEN until a Gemini error occurs in a run].
- There are no unit tests for the browser code; it needs a live run to check.

## Time saved per run
About 20–30 minutes a run, **estimated** [UNPROVEN until timed]: the hand re-runs and hand-reads of rows lost to one-off failures, and checking whether a Perplexity "no" was a real answer. Wrong counts avoided (sign-up replies read as "not named") matter more than the minutes.

## Limits / review asks
- Retry passes add up to about 3 minutes plus the re-asks per platform with missing rows, so a full run can take longer.
- The Perplexity limit can't be fixed while logged out. Rows are filled by a later re-run, or by hand.
- The Copilot location note is a keyword check (`local_signs`). A fully US view needs a US connection, which I haven't set up and won't without a go.
- Retries and pauses are constants at the top of the script. No guard, cap or routing was changed.

`2026-12-07T17:00Z ai-reach-reliability-v3.2: queued built + live-run on 7 Dec core 12 | reason: awaiting Leo review | next: ADOPT/FIX FIRST/REJECT | blocker: none`
