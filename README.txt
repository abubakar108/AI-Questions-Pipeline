BilNow AI reach test - weekly automation (v3, 30 Nov 2026)
=============================================

What's new in v3.2 (7 Dec 2026)
  - Missing rows are asked again by themselves: after the first pass each
    platform waits 90 s, opens a fresh window and re-asks its "not readable"
    rows (up to 2 extra passes).
  - One run at a time: a second run started while one is going stops itself
    ("Another AI reach test is already running").
  - Gemini: "Couldn't generate content" -> retried in a fresh tab (2 times).
  - Perplexity: has a logged-out free-use limit. "Sign up and repeat your
    request" is recorded NOT READABLE (never "not named"); waits 15 s, not
    3 min; questions about 1 minute apart. DON'T sign in - re-run later.
  - Copilot: asked as a US visitor (US market, New York time zone/location).
    Bing still uses the PC's internet address, so a row whose answer mentions
    Pakistan gets the note "mentions the PC's location ... (indicative)".

What's new in v3.1 (7 Dec 2026)
  - MONDAY SCHEDULE PAUSED. The task "BilNow AI Reach Test" is Disabled in
    Task Scheduler while the question bank grows. Run it by hand
    (run_test.bat or a run_ALL_*.bat). To turn it back on: Task Scheduler ->
    right-click the task -> Enable. Running setup_and_run.bat re-creates it.
  - Gap analysis: after every run, analysis.py writes
      ai-reach-test-<date>-analysis.xlsx
    Tabs: Summary, Actions (fixes ranked by how many missed answers they cover),
    Analysis (every answer: why BilNow lost, what to do), Competitors.
    Rule-based from the cited sources; no AI call. Leads, not verdicts: check
    the evidence HTML first; listings, pitches, replies and page changes need
    Faisal's go. Re-run by hand:  python analysis.py results\<file>.csv

What's new in v3
  - 10 platforms: ChatGPT, Google AI Mode, Google AI Overviews, Gemini, Copilot,
    Perplexity, Claude, Grok, Meta AI, DeepSeek.
      Google AI Overviews  normal Google search; ONLY the "AI Overview" box is read.
                           If Google shows no AI Overview: named = N, note says so.
      Grok, Meta AI        not readable (sign-up wall / no logged-out box, 30 Nov).
      Claude, DeepSeek     need a sign-in to ask anything, so they are recorded
                           "not readable (sign-in required)" without opening a browser.
  - Question sets (never mixed, so the weekly 12 stay comparable):
      questions.csv           Q1-Q12  the weekly test        -> ai-reach-test-<date>.csv
      questions-extended.csv  Q13-Q50 the 38 extra questions -> ai-reach-extended-<date>.csv
    The extended notes file also shows a combined named-of-50 table when the
    core file for the same date exists.
  - Parallel: every platform runs at the same time in its own window (Google AI
    Mode and AI Overviews share one worker to avoid Google CAPTCHAs).
  - <file>-gaps.csv: every answer where BilNow is NOT named, with the firms named
    instead and the domains cited. The notes list the top firms and top cited
    domains - those domains are pitch/listing targets.

Which file to double-click (launchers updated 30 Nov 2026)
  All platforms at once (parallel):
    run_ALL_core_12.bat        the weekly test: Q1-Q12 on every platform
    run_ALL_extended_38.bat    Q13-Q50 on every platform
    run_ALL_50_questions.bat   both, core first then extended
  One platform only: open that AI's folder and double-click
    core_12.bat (Q1-Q12) or extended_38.bat (Q13-Q50). Folders:
    ChatGPT, Google AI Mode, Google AI Overviews, Gemini, Copilot, Perplexity
  Every launcher CONTINUES today's file: rows already answered are skipped, blank
  or not-readable rows are asked again. Add --force to run_test.bat to redo all.
  run_test.bat       Windows Task Scheduler starts it Mondays 6:50 PM (core 12,
                     all platforms, parallel) - schedule PAUSED since 7 Dec. Keep it.
  Claude, DeepSeek, Grok, Meta AI have no launcher: they need a sign-in (Grok asks
  to sign up on every question; meta.ai shows no logged-out box), so every run
  records them "not readable" instantly.
  cleanup_old_launchers.bat  one-time: deletes the old run_only_*.bat etc.
  push_to_github.bat         pushes this folder (code only) to a GitHub repo.

What it does
  Asks the buyer questions on every platform, and writes into the "results" folder:
    ai-reach-test-<date>.csv        same columns as your template
    ai-reach-test-<date>-notes.md   named-of-12 per platform
    ai-reach-test-<date>-analysis.xlsx  why BilNow lost each answer + ranked fixes
    evidence-<date>.html            every answer, BilNow in green, firms in yellow
    run-log.txt                     what happened on each run

Which browser each platform uses
  Gemini, ChatGPT   Chrome, fresh window every run       logged_out = Y
  Google AI Mode    Chrome, saved window, never signed in  logged_out = Y
  Copilot           Edge, via Copilot Search in Bing       logged_out = Y
                    (copilot.microsoft.com needs a sign-in since Aug 2026;
                    Copilot Search in Bing does not - noted on each row)
  Perplexity        Chrome, fresh window, new thread per question  logged_out = Y
  If a platform shows a sign-in wall and you sign in at the beep, the rest of
  that platform's rows are recorded logged_out = N.

setup_logins.bat is no longer needed. Only run it if you want to check the
Edge window; answer "n" so Copilot stays logged out.

Running
  run_test.bat           normal run (the Monday 6:50 PM auto-start is paused
                         since 7 Dec 2026)
  run_test_redo_all.bat  re-asks every question, even ones already answered today
  run_only_<model>.bat   re-asks the 12 questions on ONE platform only and
                         updates the most recent CSV (and its notes/evidence):
                         run_only_gemini, run_only_google_ai_mode, run_only_chatgpt,
                         run_only_copilot, run_only_perplexity

If you hear a BEEP
  A window came to the front with a Google CAPTCHA or a sign-in page. Solve it
  or sign in yourself. The script waits 3 minutes and does nothing in the page
  meanwhile; then it carries on (or marks that question "not readable").

How "named" is decided
  BilNow must appear in the answer text. BilNow only in a link or source chip
  (e.g. "BilNow +3") is logged as "cited as a source only" - not named.
  Check the green highlights in evidence-<date>.html before reporting.

firms.txt
  The firms_named column only finds firms listed in firms.txt. When you see a
  firm in an answer that is not highlighted yellow, add it to firms.txt.
