<div align="center">

# 🔎 BilNow AI Reach Test

**A weekly, logged-out check of whether AI assistants name BilNow when buyers ask about medical billing.**

![version](https://img.shields.io/badge/version-v3-2ea44f)
![python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![playwright](https://img.shields.io/badge/playwright-chromium%20%7C%20edge-45ba4b?logo=playwright&logoColor=white)
![platform](https://img.shields.io/badge/runs%20on-Windows-0078D6?logo=windows&logoColor=white)
![schedule](https://img.shields.io/badge/schedule-Mondays%206%3A50%20PM%20PKT-orange)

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
```

---

## 🚀 Quick start

> **Windows only.** Python and Playwright are installed for you.

1. **First time only:** double-click **`setup_and_run.bat`**. It:
   - installs Python 3.12 for your user if it's missing;
   - installs Playwright and its Chromium browser;
   - schedules the test in Windows Task Scheduler for **Mondays at 6:50 PM**. If the PC is off then, it runs as soon as the PC is next on;
   - runs the test once straight away.
2. **Every week:** nothing. `run_test.bat` starts by itself on Monday evening.
3. **Any time:** double-click a launcher from the table below.
4. **Stay near the PC.** If you hear a **beep**, a window has come to the front with a Google CAPTCHA. Solve it yourself; the script waits 3 minutes.

---

## 🖱️ Which file to double-click

### All platforms at once (parallel)

| Launcher | Questions | Approx. time |
|---|---|---|
| `run_ALL_core_12.bat` | The weekly test, Q1–Q12 | ~30–45 min |
| `run_ALL_extended_38.bat` | The extra questions, Q13–Q50 | ~2 h |
| `run_ALL_50_questions.bat` | Both: core first, then extended | ~2.5–3 h |
| `run_test.bat` | Core 12 in parallel. **Task Scheduler uses this one. Keep it.** | ~30–45 min |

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
| `setup_and_run.bat` | One-time setup, schedule and first run |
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

---

## 🤖 Platforms

| Platform | How it's read | Browser | Logged out |
|---|---|---|:---:|
| **ChatGPT** | `chatgpt.com/?q=…` | Chrome, fresh window | ✅ |
| **Google AI Mode** | `google.com/search?udm=50` | Chrome, saved `google` profile (never signed in) | ✅ |
| **Google AI Overviews** | Normal Google search. **Only the "AI Overview" box is read.** No box → `N`, note *"no AI Overview shown"* | Chrome, same `google` profile | ✅ |
| **Gemini** | Types the question at `gemini.google.com` | Chrome, fresh window | ✅ |
| **Copilot** | **Copilot Search in Bing** (`copilot.microsoft.com` needs a sign-in since Aug 2026) | Edge, saved `copilot` profile | ✅ |
| **Perplexity** | New thread per question | Chrome, fresh window | ✅ |
| **Grok** | Not opened: asks to sign up before every answer | — | n/a |
| **Meta AI** | Not opened: no logged-out question box | — | n/a |
| **Claude** | Not opened: sign-in required | — | n/a |
| **DeepSeek** | Not opened: sign-in required | — | n/a |

Platforms that need a sign-in are recorded as **"not readable (sign-in required; the test never signs in)"** instantly, without opening a browser.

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
| `evidence-<date>.html` | Every answer's full text. **BilNow in green**, firms in yellow. Check this before reporting |
| `ai-reach-extended-<date>.*` | The same four files for Q13–Q50. The notes also hold a **combined named-of-50** table |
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
4. **Use `…-gaps.csv`.** The top cited domains are pitch and listing targets; the firms named instead are the competitors to study.
5. **Firm missing a yellow highlight?** Add it to `firms.txt` (one per line, aliases separated by `|`). It's picked up on the next run.
6. **Save** the dated files in the lane folder. Don't upload them anywhere else unless asked.

---

## 🧰 Troubleshooting

| Symptom | What to do |
|---|---|
| 🔔 A beep, and a window jumps to the front | Google CAPTCHA. Solve it yourself within 3 minutes |
| "Python was not found" | Run `setup_and_run.bat` once |
| Gemini "browser window closed" | Re-run `Gemini/core_12.bat`; it continues where it stopped |
| Many "not readable" rows for Google | CAPTCHAs were missed. Re-run `Google AI Mode/core_12.bat` while at the PC |
| A firm isn't highlighted | Add it to `firms.txt` |
| An AI Overview box is read wrongly | Fix the selector in `AIO_JS` in `ai_reach_test.py` |
| A platform's page changed | Update its URL or settings in `PLATFORMS` in `ai_reach_test.py` |

---

## 🗂️ Repository layout

```
bilnow-ai-reach-test/
├── ai_reach_test.py            # v3 script: 10 platforms, 50-question bank, parallel workers
├── ai_reach_test.v2.backup.py  # previous version (5 platforms, sequential)
├── questions.csv               # core Q1–Q12
├── questions-extended.csv      # extended Q13–Q50
├── firms.txt                   # firm names + aliases to detect
├── run_ALL_core_12.bat         # all platforms, weekly 12
├── run_ALL_extended_38.bat     # all platforms, Q13–Q50
├── run_ALL_50_questions.bat    # all platforms, all 50
├── run_test.bat                # scheduled Monday run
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
| **v3** | 30 Nov 2026 | 10 platforms (adds AI Overviews, Grok, Meta AI, Claude, DeepSeek); 50-question bank in two sets; parallel workers; gaps file; combined named-of-50; per-platform launcher folders |
| v2 | 24 Nov 2026 | 5 platforms (ChatGPT, Google AI Mode, Gemini, Copilot, Perplexity), one after another |

<div align="center">
<sub>Answer visibility only. Logged out, public questions, a human in the loop.</sub>
</div>
