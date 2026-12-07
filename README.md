<div align="center">

# 🔎 BilNow AI Reach Test

**A weekly, logged-out check of whether AI assistants name BilNow when buyers ask about medical billing.**

![version](https://img.shields.io/badge/version-v3-2ea44f)
![python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![playwright](https://img.shields.io/badge/playwright-chromium%20%7C%20edge-45ba4b?logo=playwright&logoColor=white)
![platform](https://img.shields.io/badge/runs%20on-Windows-0078D6?logo=windows&logoColor=white)
![schedule](https://img.shields.io/badge/schedule-paused%20(run%20by%20hand)-lightgrey)

[What it does](#-what-it-does) •
[Quick start](#-quick-start) •
[Launchers](#%EF%B8%8F-which-file-to-double-click) •
[Platforms](#-platforms) •
[Outputs](#-outputs) •
[Rules](#-ground-rules) •
[After a run](#-after-a-run) •
[Troubleshooting](#-troubleshooting)

</div>

---

## 📌 What it does

The script asks AI assistants the questions a real buyer would ask, such as *"What is the best medical billing company for small practices?"*. It then records, for every answer:

| Recorded | Meaning |
|---|---|
| ✅ **Is BilNow named?** | Only if the word BilNow appears in the visible answer text |
| 🔢 **Position** | Where BilNow appears among the firms named |
| 🏢 **Firms named instead** | Competitors the AI recommends (matched from [`firms.txt`](firms.txt)) |
| 🔗 **Cited domains** | The sites the AI used as sources: pitch and listing targets |

The headline number is **named-of-12**: how many of the 12 core questions name BilNow on each platform. It's counted from the results file only.

```mermaid
flowchart LR
    Q[questions.csv<br/>Q1–Q12] --> S[ai_reach_test.py]
    X[questions-extended.csv<br/>Q13–Q50] --> S
    F[firms.txt] --> S
    S -->|logged-out browser<br/>per platform| P((10 AI platforms))
    P --> S
    S --> C[results CSV]
    S --> N[notes.md<br/>named-of-12]
    S --> G[gaps.csv]
    S --> E[evidence.html]
    C --> A[analysis.py] --> AX[analysis.xlsx<br/>why + what to do]
```

After every run, **`analysis.py`** turns the results into an Excel file that says, for each answer, **why BilNow lost** (which directories, articles, competitor pages or forums the AI leaned on) and **what to do** (get listed, pitch an article, write a page), ranked by how many missed answers each fix covers. See [Gap analysis](#-gap-analysis-analysisxlsx).

---

## 🚀 Quick start

> **Windows only.** Python and Playwright are installed for you.

1. **First time only:** double-click **`setup_and_run.bat`**. It:
   - installs Python 3.12 for your user if it's missing;
   - installs Playwright, its Chromium browser and openpyxl (for the Excel analysis);
   - schedules the test in Windows Task Scheduler for **Mondays at 6:50 PM**. If the PC is off then, it runs as soon as the PC is next on;
   - runs the test once straight away.
2. **Every week:** run it by hand for now (see below).
3. **Any time:** double-click a launcher from the table below.

> [!NOTE]
> **The Monday schedule is paused (7 Dec 2026)** while the question bank is being expanded. The task *BilNow AI Reach Test* is still in Task Scheduler but **Disabled**. To turn it back on: Task Scheduler → right-click the task → **Enable**. Running `setup_and_run.bat` again also re-creates the schedule, so don't run it while the pause should hold.
4. **Stay near the PC.** If you hear a **beep**, a window has come to the front with a Google CAPTCHA. Solve it yourself; the script waits 3 minutes.

---

## 🖱️ Which file to double-click

### All platforms at once (parallel)

| Launcher | Questions | Approx. time |
|---|---|---|
| `run_ALL_core_12.bat` | The weekly test, Q1–Q12 | ~30–45 min |
| `run_ALL_extended_38.bat` | The extra questions, Q13–Q50 | ~2 h |
| `run_ALL_50_questions.bat` | Both: core first, then extended | ~2.5–3 h |
| `run_test.bat` | Core 12 in parallel. **Task Scheduler uses this one (schedule paused). Keep it.** | ~30–45 min |

### One platform only

Open that platform's folder and double-click `core_12.bat` (Q1–Q12) or `extended_38.bat` (Q13–Q50):

```
📁 ChatGPT/            📁 Google AI Mode/       📁 Google AI Overviews/
📁 Gemini/             📁 Copilot/              📁 Perplexity/
```

> [!NOTE]
> Every launcher **continues today's file**. Rows already answered are skipped; blank or "not readable" rows are asked again. To redo everything, run `run_test.bat --force`.

### Other files

| File | Purpose |
|---|---|
| `setup_and_run.bat` | One-time setup, schedule and first run (re-creates the Monday schedule) |
| `analysis.py` | Gap analysis: runs by itself after every test; run it by hand to redo an old file |
| `setup_logins.bat` | No longer needed. Only opens the Edge window to check it; answer **n** so Copilot stays logged out |
| `push_to_github.bat` | Pushes the **code** to this repo (profiles and results are excluded) |

---

## 💻 Command line

```powershell
python ai_reach_test.py [options]
```

| Flag | What it does |
|---|---|
| `--set core\|extended` | `core` = Q1–Q12 (default), `extended` = Q13–Q50. The two sets are never mixed |
| `--parallel` | Runs every platform group at the same time |
| `--platforms "A,B"` | Only these platforms, e.g. `"Copilot,Perplexity"` |
| `--questions 1-12` | Only these questions, e.g. `3-12` or `1,4,7` |
| `--force` | Redo rows already filled today |
| `--latest` | Update the most recent results file instead of today's |
| `--setup` | Open the saved browser profiles (to check settings; never to sign in for the test) |
| `--out <folder>` | Output folder (default `results/`) |

**Examples**

```powershell
python ai_reach_test.py --set core --parallel
python ai_reach_test.py --set extended --parallel
python ai_reach_test.py --platforms "Gemini" --questions 5-8 --force
```

**Gap analysis on its own** (e.g. after hand-filling rows in the CSV, or for an older run):

```powershell
python analysis.py results/ai-reach-test-30nov.csv
python analysis.py
```

With no file named, it uses the newest results CSV.

---

## 🤖 Platforms

| Platform | How it's read | Browser | Logged out |
|---|---|---|:---:|
| **ChatGPT** | `chatgpt.com/?q=…` | Chrome, fresh window | ✅ |
| **Google AI Mode** | `google.com/search?udm=50` | Chrome, saved `google` profile (never signed in) | ✅ |
| **Google AI Overviews** | Normal Google search. **Only the "AI Overview" box is read.** No box → `N`, note *"no AI Overview shown"* | Chrome, same `google` profile | ✅ |
| **Gemini** | Types the question at `gemini.google.com`. If Gemini replies *"Couldn't generate content"* or clears the page, the question is retried in a fresh tab (up to 2 times) | Chrome, fresh window | ✅ |
| **Copilot** | **Copilot Search in Bing** (`copilot.microsoft.com` needs a sign-in since Aug 2026), **asked as a US visitor**: US market (`mkt=en-US&cc=US`), New York time zone and location, Bing cookies cleared before each question | Edge, saved `copilot` profile | ✅ |
| **Perplexity** | New thread per question, about 1 minute apart. Logged-out Perplexity has a **free-use limit**: over it, it replies *"Sign up and repeat your request"*. Those rows are **not readable**, never "not named"; the script waits 15 s (not 3 min) and moves on | Chrome, fresh window | ✅ |
| **Grok** | Not opened: asks to sign up before every answer | — | n/a |
| **Meta AI** | Not opened: no logged-out question box | — | n/a |
| **Claude** | Not opened: sign-in required | — | n/a |
| **DeepSeek** | Not opened: sign-in required | — | n/a |

Platforms that need a sign-in are recorded as **"not readable (sign-in required; the test never signs in)"** instantly, without opening a browser.

**Missing rows are asked again by themselves.** After the first pass over the questions, each platform waits 90 seconds, opens a fresh window and asks its "not readable" rows again, up to **2 extra passes** (`RETRY_PASSES`, `RETRY_COOLDOWN_S` at the top of `ai_reach_test.py`). Platforms that always need a sign-in are not retried. Rows still missing after that can be filled later the same day by double-clicking any launcher: it only asks the missing rows.

**One run at a time.** A run writes `results/.run.lock` while it's going. If a second run is started meanwhile (a double-click while the scheduled one is running, say), it logs *"Another AI reach test is already running"* and stops, leaving the first one to finish. A lock left behind by a crashed or stopped run is replaced automatically.

> [!NOTE]
> **Copilot and location.** Bing fits answers to the PC's internet address. From a Pakistan connection some Copilot answers still add lines like *"tailored to Pakistan?"* even with the US settings. Those rows get the note **"answer mentions the PC's location (Pakistan), not a US view (indicative)"**. A fully US view needs the PC on a US connection.

<details>
<summary><b>How parallel mode works</b></summary>

<br>

- One worker process per platform group:
  `[Google AI Mode + AI Overviews]` · `[Gemini]` · `[ChatGPT]` · `[Copilot]` · `[Perplexity]` · `[Claude, DeepSeek, Grok, Meta AI]`
- Google AI Mode and AI Overviews share one worker, so Google isn't hit twice at once. This keeps CAPTCHAs down.
- Each worker writes a part file to `results/parts/`. The parent process merges them into one CSV at the end.
- One browser driver per Chrome profile, and every tab it opens is closed.

</details>

---

## 📂 Outputs

Everything is written to `results/`. `<date>` looks like `30nov`.

| File | Contents |
|---|---|
| `ai-reach-test-<date>.csv` | Core 12: one row per question × platform |
| `ai-reach-test-<date>-notes.md` | **Named-of-12 per platform**, where BilNow is named or only cited, top firms and domains in the gaps |
| `ai-reach-test-<date>-gaps.csv` | Every answer where BilNow is **not** named: question, platform, firms named instead, cited domains |
| `ai-reach-test-<date>-analysis.xlsx` | **Why BilNow lost each answer and what to do about it.** Tabs: Summary, Actions, Analysis, Competitors. See below |
| `evidence-<date>.html` | Every answer's full text. **BilNow in green**, firms in yellow. Check this before reporting |
| `ai-reach-extended-<date>.*` | The same five files for Q13–Q50. The notes also hold a **combined named-of-50** table |
| `run-log.txt` | What happened on each run |

<details>
<summary><b>CSV columns</b></summary>

<br>

| Column | Values |
|---|---|
| `question_no` | 1–50 |
| `question` | The exact question asked |
| `platform` | e.g. `Copilot` |
| `read_time_pkt` | When the answer was read (PKT) |
| `logged_out (Y/N)` | `Y` unless someone signed in at a beep |
| `bilnow_named (Y/N)` | `Y` only if BilNow is in the answer text |
| `bilnow_position` | BilNow's rank among firms named |
| `firms_named` | Firms found from `firms.txt` |
| `cited_domains` | Source domains (the platform's own domains are excluded) |
| `notes` | e.g. "cited as a source only", "no AI Overview shown", "not readable" |

</details>

### 🧠 Gap analysis (`analysis.xlsx`)

Written by `analysis.py` at the end of every run (core and extended). It uses only what the run recorded: whether BilNow was named, its position, the firms named and the domains cited. **Rule-based: no AI call, nothing is sent anywhere.** If it fails, the test itself still finishes; the log says how to re-run it.

| Tab | What's in it |
|---|---|
| **Summary** | Named-of-N per platform split into Win / Named, buried / Cited only / Gap, plus the top 10 competitors and top 10 actions |
| **Actions** | One row per fix, **ranked by how many missed answers it covers**: type, target, what to do, questions, platforms, who must give the go |
| **Analysis** | Every question × platform: result (colour-coded), firms named, sources by type, **Why** and **What to do** |
| **Competitors** | Each firm: times named where BilNow is missing, times named first, whether its own site is cited, questions lost to it, and how it wins |

**Result per answer**

| Result | Meaning |
|---|---|
| Win | BilNow named in the top 3 |
| Named, buried | BilNow named, position 4 or lower |
| Cited only | The AI used bilnow.com as a source but didn't name BilNow |
| Gap | BilNow not named |
| No AI answer / Not readable | Skipped (no AI Overview shown, or sign-in needed) |

**How "why" and "what to do" are decided:** each cited domain is sorted into a type, and each type gives a reason and a fix.

| Cited source | Why BilNow lost | What to do (type) |
|---|---|---|
| Directory / review site (G2, Capterra, GoodFirms, Clutch…) | The answer leans on a directory where BilNow is weak | Complete profile + genuine reviews there (**Listing**) |
| Article / blog by a third party | A list article picks the firms | Pitch the site to add BilNow (**Pitch**) |
| A competitor's own site (from `firms.txt`) or another billing company's blog | Their page answers the question | Write or sharpen a BilNow page for that question (**Page**) |
| Forum / social (Reddit, Quora, LinkedIn…) | Community threads are used | Draft an honest reply for approval (**Reply**) |
| bilnow.com, but not named | The AI read BilNow's page but didn't name it | Make that page answer the question in its first lines (**Page**) |
| No sources shown | The model answers from memory | Long game: more listings and list-article mentions (**Watch**) |

> [!WARNING]
> These are **leads, not verdicts**. Check the answer in `evidence-<date>.html` before acting. Listings, pitches, replies and page changes are public or speak for BilNow, so each needs Faisal's go (the **Needs a go from** column). Never offer anything in return for a review or a link.

To tune the rules, edit the domain lists at the top of `analysis.py` (`DIRECTORIES`, `COMMUNITY`, `VENDOR_WORDS`) or add firms to `firms.txt`. Run `python -m unittest test_analysis` after any change.

> [!IMPORTANT]
> `results/` and `profiles/` are in `.gitignore`. Results stay on the PC and are shared through the lane folder, **not** this repo. Browser profiles hold cookies and must never be committed.

---

## ❓ Question bank

None of the questions mentions BilNow. All are public buyer questions with no company or client data.

<details>
<summary><b>Core set: Q1–Q12</b> (<code>questions.csv</code>, the weekly test)</summary>

<br>

| # | Topic | # | Topic |
|---|---|---|---|
| 1 | Best company for small practices | 7 | Ophthalmology |
| 2 | Best company reviews | 8 | Chiropractic |
| 3 | AI billing services | 9 | Physical therapy |
| 4 | Urology | 10 | Outsourced billing cost |
| 5 | Mental health | 11 | % of collections |
| 6 | Cardiology | 12 | Outsource vs in-house |

</details>

<details>
<summary><b>Extended set: Q13–Q50</b> (<code>questions-extended.csv</code>, 38 questions)</summary>

<br>

- **Rankings:** top companies in the US; solo practitioners; independent practices; best companies in NY, CA, TX, VA
- **Specialties:** dental, oncology, SUD, IOP, RPM, CCM, general surgery, behavioral health
- **Payers and rules:** Medicare, Medicare Advantage prior auth, prior authorization services, eligibility verification, No Surprises Act IDR, NY workers' comp
- **Pricing and terms:** fair %, no setup fee, no long-term contract, flat rate
- **Buying process:** how to switch, how to choose, questions to ask
- **Capabilities:** any EHR, HIPAA compliant, denial management, old A/R recovery
- **Category:** best RCM for small practices, best outsourced RCM
- **Reviews:** best reviews on Trustpilot or G2
- **Education:** pros and cons of outsourcing, reducing denials, time to get paid after switching

The bank can grow to 100: add Q51+ to `questions-extended.csv`.

</details>

---

## 🛡️ Ground rules

> [!CAUTION]
> These rules are never broken.

- 🔐 **No BilNow logins or keys.** The test runs on a personal machine.
- 🚪 **Logged-out reads only.** If a platform needs a sign-in, the row is "not readable". No personal accounts and **no new accounts**.
- 🤖 **The script never signs in and never solves a CAPTCHA.** It beeps and waits for a person. If it fails, the row is read by hand.
- 🟢 **"Named" means the word BilNow appears in the visible answer text.** A link, citation or source chip alone (e.g. *"BilNow +3"*) is logged as **"cited as a source only"** and does not count.
- 📝 If someone signs in at a beep, that platform's remaining rows are marked `logged_out = N`. Google AI Mode rows read while signed in are marked **indicative**.
- 🧪 Public buyer questions only. No company or client data.
- 👀 Results are reviewed by the lane manager before anyone relies on them.

---

## ✅ After a run

1. **Open `…-notes.md`** and copy the named-of-12 per platform into the daily line. Each result carries its own test date.
2. **Check `evidence-<date>.html`.** Spot-check the green highlights before reporting.
3. **Hand-read** any row marked "hand-read needed", or "not readable" because of a CAPTCHA or timeout, and fill it in the CSV.
4. **Open `…-analysis.xlsx`.** Start on the **Actions** tab: the top rows are the fixes that cover the most missed answers. If you hand-filled rows in step 3, re-run `python analysis.py` first. (`…-gaps.csv` still has the raw list.)
5. **Firm missing a yellow highlight?** Add it to `firms.txt` (one per line, aliases separated by `|`). It's picked up on the next run.
6. **Save** the dated files in the lane folder. Don't upload them anywhere else unless asked.

---

## 🧰 Troubleshooting

| Symptom | What to do |
|---|---|
| 🔔 A beep, and a window jumps to the front | Google CAPTCHA. Solve it yourself within 3 minutes |
| "Python was not found" | Run `setup_and_run.bat` once |
| Gemini "browser window closed" | Re-run `Gemini/core_12.bat`; it continues where it stopped |
| Gemini "not readable (the platform failed to answer after 3 tries)" | Gemini kept erroring. Re-run `Gemini/core_12.bat` later |
| Perplexity "not readable (sign-in wall…)" on many rows | Its logged-out free-use limit was hit. **Don't sign in.** Re-run `Perplexity/core_12.bat` a few hours later; it asks only the missing rows |
| "Another AI reach test is already running" | Wait for that run to finish. If you're sure none is running, delete `results/.run.lock` |
| Copilot rows noted "mentions the PC's location" | Bing localised the answer to Pakistan; treat the row as indicative (see Platforms) |
| Many "not readable" rows for Google | CAPTCHAs were missed. Re-run `Google AI Mode/core_12.bat` while at the PC |
| A firm isn't highlighted | Add it to `firms.txt` |
| No `-analysis.xlsx` after a run | Check `run-log.txt` for "Analysis not written". Usually openpyxl is missing: run `setup_and_run.bat` or `python -m pip install openpyxl`, then `python analysis.py`. Without openpyxl it writes `-analysis-*.csv` files instead |
| "-analysis-unsaved-copy.xlsx" appeared | The analysis file was open in Excel. Close it and re-run `python analysis.py` |
| A site is in the wrong type (e.g. a vendor blog marked as an article) | Add it to the lists at the top of `analysis.py` |
| An AI Overview box is read wrongly | Fix the selector in `AIO_JS` in `ai_reach_test.py` |
| A platform's page changed | Update its URL or settings in `PLATFORMS` in `ai_reach_test.py` |

---

## 🗂️ Repository layout

```
bilnow-ai-reach-test/
├── ai_reach_test.py            # v3 script: 10 platforms, 50-question bank, parallel workers
├── ai_reach_test.v2.backup.py  # previous version (5 platforms, sequential)
├── analysis.py                 # gap analysis -> <results>-analysis.xlsx (runs after every test)
├── test_analysis.py            # tests for analysis.py (synthetic rows)
├── questions.csv               # core Q1–Q12
├── questions-extended.csv      # extended Q13–Q50
├── firms.txt                   # firm names + aliases to detect
├── run_ALL_core_12.bat         # all platforms, weekly 12
├── run_ALL_extended_38.bat     # all platforms, Q13–Q50
├── run_ALL_50_questions.bat    # all platforms, all 50
├── run_test.bat                # Monday run (schedule paused since 7 Dec 2026)
├── setup_and_run.bat           # one-time setup + schedule
├── setup_logins.bat            # optional Edge check (not needed)
├── push_to_github.bat          # push code to this repo
├── ChatGPT/ … Perplexity/      # per-platform core_12.bat / extended_38.bat
├── README.md                   # this file
├── README.txt                  # plain-text guide for the PC
├── profiles/                   # (git-ignored) saved browser profiles
└── results/                    # (git-ignored) all outputs
```

---

## 🕓 Changelog

| Version | Date | Changes |
|---|---|---|
| **v3.2** | 7 Dec 2026 | Missing rows retried automatically (2 extra passes); one run at a time (run lock); Gemini retries on "Couldn't generate content"; Perplexity "Sign up and repeat" replies and empty home pages are never counted as answers, 15 s wall wait, slower pace; Copilot asked as a US visitor and localised answers flagged |
| v3.1 | 7 Dec 2026 | Gap analysis: `analysis.py` writes `-analysis.xlsx` after every run (why BilNow lost each answer, ranked fixes, competitor table); openpyxl added to setup; Monday schedule paused |
| v3 | 30 Nov 2026 | 10 platforms (adds AI Overviews, Grok, Meta AI, Claude, DeepSeek); 50-question bank in two sets; parallel workers; gaps file; combined named-of-50; per-platform launcher folders |
| v2 | 24 Nov 2026 | 5 platforms (ChatGPT, Google AI Mode, Gemini, Copilot, Perplexity), one after another |

<div align="center">
<sub>Answer visibility only. Logged out, public questions, a human in the loop.</sub>
</div>
