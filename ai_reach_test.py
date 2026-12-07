"""
BilNow weekly AI-reach test (v3: 10 platforms, 50-question bank, parallel workers).

Asks the 12 buyer questions (questions.csv) on Gemini, Google AI Mode, ChatGPT,
Copilot and Perplexity, and writes:
    results/ai-reach-test-<date>.csv          same columns as the template
    results/ai-reach-test-<date>-notes.md     named-of-12 per platform
    results/evidence-<date>.html              every answer, with BilNow and firms highlighted
    results/run-log.txt

How each platform is read:
    Gemini, ChatGPT   Chrome, brand-new profile every run  -> logged out (Y)
    Google AI Mode    Chrome, saved profile "profiles/google", never signed in -> logged out (Y).
                      If Google shows a CAPTCHA, the script beeps and waits for you to solve it.
    Copilot           Microsoft Edge, saved logged-out profile, via Copilot Search in Bing
                      (copilot.microsoft.com itself needs a sign-in since Aug 2026).
    Perplexity        Chrome, brand-new profile, logged out; a new thread for every question.
    If a sign-in wall appears and you sign in at the beep, the rest of that platform is logged_out = N.

The script never signs in, never types a password and never solves a CAPTCHA.
When a CAPTCHA or sign-in wall appears it waits (default 3 minutes) for you to do it.

"Named" = BilNow in the answer text itself. BilNow appearing only in a link,
source chip or button (e.g. "BilNow +3") is logged as a citation, not as named.

v3 additions (30 Nov 2026):
  - 10 platforms: Gemini, Google AI Mode, Google AI Overviews, ChatGPT, Copilot, Perplexity,
    Grok, Meta AI, Claude, DeepSeek. Claude and DeepSeek need a sign-in, so they are recorded
    "not readable (sign-in required)" without opening a browser. Grok and Meta AI are tried
    logged out; after 2 sign-in walls in a row the rest of that platform is marked not readable.
  - Two question sets, never mixed:  --set core      questions.csv (Q1-Q12, the weekly test)
                                     --set extended  questions-extended.csv (Q13-Q50)
    core writes ai-reach-test-<date>.csv; extended writes ai-reach-extended-<date>.csv.
  - --parallel runs one worker per platform group at the same time (Google AI Mode and
    AI Overviews share one worker so Google is not hit twice at once), then merges the parts.
  - Each run also writes <file>-gaps.csv: every question where BilNow is not named, with the
    firms named instead and the domains cited.

Usage:
  python ai_reach_test.py                         full test (core set, one platform at a time)
  python ai_reach_test.py --parallel              core set, all platforms at the same time
  python ai_reach_test.py --set extended --parallel   the 38 extra questions (Q13-Q50)
  python ai_reach_test.py --force                 redo rows already filled today
  python ai_reach_test.py --platforms Copilot,Perplexity --questions 1-12
  python ai_reach_test.py --setup                 open the saved profiles to sign in / set options
"""
import argparse
import csv
import datetime as dt
import html
import json
import random
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlparse

HERE = Path(__file__).resolve().parent
PROFILES = HERE / "profiles"
PKT = dt.timezone(dt.timedelta(hours=5))
HUMAN_WAIT_S = 180          # how long to wait for you to pass a CAPTCHA or sign-in wall
RETRY_PASSES = 2            # after the first pass, ask "not readable" rows again up to this many times
RETRY_COOLDOWN_S = 90       # pause (fresh browser window) before each retry pass
# A US visitor's window (New York): used for platforms with us_context=True.
US_CONTEXT = dict(timezone_id="America/New_York", geolocation={"latitude": 40.7128, "longitude": -74.0060},
                  permissions=["geolocation"])
HEADLESS = bool(__import__("os").environ.get("AIRT_HEADLESS"))  # testing only

COLUMNS = [
    "question_no", "question", "platform", "read_time_pkt", "logged_out (Y/N)",
    "bilnow_named (Y/N)", "bilnow_position", "firms_named", "cited_domains", "notes",
]

GOOGLE_OWN = ["google.com", "gstatic.com", "googleusercontent.com", "youtube.com",
              "googleapis.com", "google.com.pk", "blog.google", "withgoogle.com",
              "gemini.google", "gemini.google.com", "g.co", "goo.gl", "support.google.com"]
PLATFORMS = {
    # 7 Dec 2026: Gemini sometimes replies "Couldn't generate content. Try again. (1211)" and then clears
    # the page. The question is retried in a fresh tab (retries=2) instead of waiting 3 minutes on a blank page.
    "Gemini": dict(url="https://gemini.google.com/app?hl=en", mode="type", browser="chrome",
                   profile=None, own=GOOGLE_OWN, gap=(5, 10), retries=2, needs_question=True),
    "Google AI Mode": dict(url="https://www.google.com/search?udm=50&hl=en&q={q}", mode="url",
                           browser="chrome", profile="google", own=GOOGLE_OWN, gap=(15, 30),
                           warmup="https://www.google.com/?hl=en"),
    "ChatGPT": dict(url="https://chatgpt.com/?q={q}", mode="url", browser="chrome", profile=None,
                    own=["openai.com", "chatgpt.com", "oaistatic.com", "oaiusercontent.com"], gap=(5, 10)),
    # copilot.microsoft.com needs a sign-in since 31 Aug 2026; Copilot Search in Bing does not.
    # 7 Dec 2026: Copilot fitted answers to the PC's location ("practices in Punjab, Pakistan"). BilNow's
    # buyers are US practices, so Copilot is asked as a US visitor: US market in the address (mkt/cc, like
    # gl=us for AI Overviews) and a US time zone + location for the window (US_CONTEXT).
    "Copilot": dict(url="https://www.bing.com/copilotsearch?q={q}&FORM=CSSCOP&setlang=en-US&mkt=en-US&cc=US",
                    mode="url", browser="msedge", profile="copilot",
                    rownote="read via Copilot Search in Bing as a US visitor (copilot.microsoft.com needs sign-in)",
                    own=["microsoft.com", "bing.com", "msn.com", "live.com",
                    "microsoftonline.com", "office.com", "cloud.microsoft"], gap=(6, 12), us_context=True,
                    local_signs=["pakistan", "punjab", "lahore", "karachi", "islamabad", "rawalpindi"]),
    # 7 Dec 2026: logged-out Perplexity has a free-use limit per connection. Over it, it answers
    # "Sign up and repeat your request." and shows a sign-in wall. The test never signs in, so: those rows
    # are "not readable (sign-in wall)", not "BilNow not named"; no 3-minute wait for a sign-in nobody
    # should do (human_wait=15); questions are spaced out (gap) to stay under the limit; a later re-run
    # fills only the missing rows.
    "Perplexity": dict(url="https://www.perplexity.ai/search/new?q={q}", mode="url", browser="chrome",
                       profile=None, own=["perplexity.ai", "pplx.ai"], gap=(40, 75), human_wait=15,
                       needs_question=True),
    # v3: plain Google search; only the "AI Overview" box is read (organic results are ignored).
    "Google AI Overviews": dict(url="https://www.google.com/search?hl=en&gl=us&q={q}", mode="url",
                                browser="chrome", profile="google", own=GOOGLE_OWN, gap=(15, 30),
                                extract="aio", warmup="https://www.google.com/?hl=en"),
    # 30 Nov run: Grok showed a sign-up wall on every question and meta.ai showed no logged-out
    # question box, so both are recorded not readable without opening a browser (like Claude/DeepSeek).
    "Grok": dict(url="https://grok.com/", login_required=True,
                 nr_reason="Grok asks to sign up before every answer; the test never signs in",
                 own=["grok.com", "x.ai", "x.com", "twitter.com", "twimg.com"]),
    "Meta AI": dict(url="https://www.meta.ai/", login_required=True,
                    nr_reason="meta.ai shows no logged-out question box; the test never signs in",
                    own=["meta.ai", "meta.com", "facebook.com", "fbcdn.net", "instagram.com", "fb.com"]),
    # Need a sign-in to ask anything; the test never signs in.
    "Claude": dict(url="https://claude.ai/new", login_required=True, own=["claude.ai", "anthropic.com"]),
    "DeepSeek": dict(url="https://chat.deepseek.com/", login_required=True, own=["deepseek.com"]),
}

# Column order in the CSV and the order platforms run in (sequential mode).
PLATFORM_ORDER = ["ChatGPT", "Google AI Mode", "Google AI Overviews", "Gemini", "Copilot", "Perplexity",
                  "Claude", "Grok", "Meta AI", "DeepSeek"]
# Parallel workers: Google AI Mode + AI Overviews share one worker (same Google profile, fewer CAPTCHAs).
WORKER_GROUPS = [["Google AI Mode", "Google AI Overviews"], ["Gemini"], ["ChatGPT"], ["Copilot"],
                 ["Perplexity"], ["Claude", "DeepSeek", "Grok", "Meta AI"]]
SETS = {
    "core": dict(file="questions.csv", prefix="ai-reach-test", ev="evidence"),
    "extended": dict(file="questions-extended.csv", prefix="ai-reach-extended", ev="evidence-extended"),
}

# Finds the "AI Overview" box on a Google results page and returns only its text and links.
AIO_JS = r"""
() => {
  const heads = [...document.querySelectorAll('h1,h2,h3,div,span')]
     .filter(e => (e.textContent || '').trim() === 'AI Overview' && e.getClientRects().length);
  if (!heads.length) return {found: false};
  let box = heads[0];
  for (let i = 0; i < 12 && box.parentElement; i++) {
    box = box.parentElement;
    if ((box.innerText || '').length > 600) break;
  }
  const chip = 'a,button,[role=button],[role=link]';
  const prose = [], chips = [];
  const w = document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = w.nextNode())) {
    const t = n.nodeValue.trim(); const el = n.parentElement;
    if (!t || !el || el.closest('script,style,noscript')) continue;
    if (!el.getClientRects().length) continue;
    (el.closest(chip) ? chips : prose).push(t);
  }
  const hrefs = [...box.querySelectorAll('a[href]')].map(a => a.href);
  return {found: true, text: box.innerText || '', prose: prose.join(' '), chips: chips.join(' | '), hrefs};
}
"""

DISMISS_TEXTS = ["Stay logged out", "Continue without signing in", "Continue without account",
                 "Reject all", "Accept all", "Not now", "Maybe later", "No thanks", "Got it",
                 "Dismiss"]
CAPTCHA_SIGNS = ["unusual traffic", "captcha", "verify you are human", "are you a robot",
                 "i'm not a robot", "verify you are a human", "complete the security check",
                 "checking your browser", "press and hold", "our systems have detected"]
SIGNIN_URL_SIGNS = ["accounts.google.com", "login.live.com", "login.microsoftonline.com",
                    "auth.openai.com", "/login", "/signin", "/sign-in", "/auth/"]
SIGNIN_TEXT_SIGNS = ["sign in to continue", "log in to continue", "sign in to use",
                     "log in to use", "sign up to continue", "please sign in", "sign into copilot",
                     "you've reached your limit", "you have reached your limit",
                     "you've hit the free limit", "sign up and repeat your request",
                     "sign in to continue using perplexity"]
# The platform itself failed to answer (not a wall): retry the question in a fresh tab.
ERROR_TEXT_SIGNS = ["couldn't generate content", "could not generate content", "something went wrong",
                    "an error occurred. please try again", "network error. please try again"]
INPUT_SELECTOR = ('textarea:visible, div[contenteditable="true"]:visible, '
                  '[role="textbox"]:visible')

# Text of the page split into prose (outside links/buttons) and chip text (inside them).
EXTRACT_JS = r"""
() => {
  const skip = 'script,style,noscript,nav,header,footer,[role=navigation]';
  const chip = 'a,button,[role=button],[role=link]';
  const prose = [], chips = [];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = w.nextNode())) {
    const t = n.nodeValue.trim();
    const el = n.parentElement;
    if (!t || !el || el.closest(skip)) continue;
    if (!el.getClientRects().length) continue;            // hidden
    (el.closest(chip) ? chips : prose).push(t);
  }
  return {prose: prose.join(' '), chips: chips.join(' | ')};
}
"""

LOG_FILE = None
LOG_PREFIX = ""


def log(msg):
    stamp = dt.datetime.now(PKT).strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {LOG_PREFIX}{msg}"
    print(line, flush=True)
    if LOG_FILE:
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass


def beep():
    try:
        import winsound
        for _ in range(3):
            winsound.Beep(1200, 250)
    except Exception:
        print("\a", end="", flush=True)


def file_tag(day):
    return f"{day.day}{day.strftime('%b').lower()}"


def parse_range(spec):
    if not spec:
        return None
    nums = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            nums.update(range(int(a), int(b) + 1))
        elif part:
            nums.add(int(part))
    return nums


def load_questions(path):
    questions, platforms = {}, []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            questions[int(row["question_no"])] = row["question"].strip()
            p = row.get("platform", "").strip()
            if p and p not in platforms:
                platforms.append(p)
    return sorted(questions.items()), platforms


def name_pattern(n):
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(n).replace(r"\ ", " ").replace(" ", r"[\s\-]?")
                      + r"(?![A-Za-z0-9])", re.I)


def load_firms(path):
    firms = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                names = [n.strip() for n in line.split("|") if n.strip()]
                firms.append((names[0], [name_pattern(n) for n in names]))
    return firms


BILNOW_DOMAIN = re.compile(r"(?:https?://)?(?:www\.)?bilnow\.com\S*", re.I)
BILNOW_NAME = name_pattern("BilNow")


def analyse(prose, chips, firms):
    """named: BilNow in the answer text (not only in a link/chip)."""
    prose_clean = BILNOW_DOMAIN.sub(" ", prose)
    m = BILNOW_NAME.search(prose_clean)
    named = bool(m)
    cited = bool(BILNOW_NAME.search(chips) or BILNOW_DOMAIN.search(chips) or BILNOW_DOMAIN.search(prose))
    found = []
    for display, pats in firms:
        hits = [p.search(prose_clean) for p in pats]
        hits = [h.start() for h in hits if h]
        if hits:
            found.append((min(hits), display))
    if named:
        found.append((m.start(), "BilNow"))
    found.sort()
    order = []
    for _, name in found:
        if name not in order:
            order.append(name)
    return named, cited, order, (str(order.index("BilNow") + 1) if named else "")


def domain_of(href):
    try:
        u = urlparse(href)
    except ValueError:
        return ""
    if u.scheme not in ("http", "https"):
        return ""
    host = (u.hostname or "").lower()
    if host.endswith("bing.com") and u.path.startswith("/ck/"):
        enc = (parse_qs(u.query).get("u") or [""])[0]
        if enc.startswith("a1"):
            import base64
            try:
                s = enc[2:]
                return domain_of(base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "ignore"))
            except Exception:
                return ""
        return ""
    if host.endswith("google.com") and u.path == "/url":
        target = (parse_qs(u.query).get("q") or parse_qs(u.query).get("url") or [""])[0]
        return domain_of(target) if target else ""
    return host[4:] if host.startswith("www.") else host


def cited_domains(page, own):
    hrefs = []
    for fr in content_frames(page):
        try:
            hrefs += fr.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
        except Exception:
            pass
    out = []
    for h in hrefs:
        d = domain_of(h)
        if d and not any(d == o or d.endswith("." + o) for o in own) and d not in out:
            out.append(d)
    return out


# --------------------------------------------------------------------------- browser

def content_frames(page):
    """Main page plus embedded frames that hold content (skips hidden sign-in helper frames)."""
    out = []
    for fr in page.frames:
        u = (fr.url or "").lower()
        if fr is not page.main_frame and ("/fd/auth" in u or "signin" in u or u in ("", "about:blank")):
            continue
        out.append(fr)
    return out


def body_text(page):
    parts = []
    for fr in content_frames(page):
        try:
            parts.append(fr.inner_text("body", timeout=5000))
        except Exception:
            pass
    return "\n".join(parts)


def dismiss_popups(page):
    for label in DISMISS_TEXTS:
        try:
            loc = page.get_by_role("button", name=label, exact=True)
            if loc.count() == 0:
                loc = page.get_by_role("link", name=label, exact=True)
            if loc.count() and loc.first.is_visible():
                loc.first.click(timeout=2000)
                page.wait_for_timeout(800)
        except Exception:
            pass


def detect_wall(page, text=None):
    url = (page.url or "").lower()
    low = (text if text is not None else body_text(page)).lower()
    if any(s in low for s in CAPTCHA_SIGNS) or "/sorry/" in url or "challenge" in url:
        return "captcha"
    if any(s in url for s in SIGNIN_URL_SIGNS) or any(s in low for s in SIGNIN_TEXT_SIGNS):
        return "signin"
    return None


def wait_for_human(page, platform, kind, wait_s=None):
    """Beeps, brings the window to the front and waits for you. Does nothing in the page."""
    HUMAN_WAIT = wait_s or HUMAN_WAIT_S
    what = "solve the CAPTCHA" if kind == "captcha" else "sign in yourself (or wait to skip)"
    log(f"*** ACTION NEEDED in the {platform} window: {what}. Waiting up to {HUMAN_WAIT} seconds...")
    try:
        page.bring_to_front()
    except Exception:
        pass
    beep()
    deadline = time.time() + HUMAN_WAIT
    while time.time() < deadline:
        time.sleep(2)
        try:
            if detect_wall(page) is None:
                log(f"{platform}: cleared, continuing in 5 seconds")
                time.sleep(5)
                return True
        except Exception:
            return False
    log(f"{platform}: not cleared within {HUMAN_WAIT} seconds, skipping this question")
    return False


def type_question(page, question):
    try:
        box = page.locator(INPUT_SELECTOR).first
        box.wait_for(state="visible", timeout=15000)
        box.click(timeout=5000)
        page.keyboard.press("Control+A")
        page.keyboard.press("Delete")
        page.keyboard.type(question, delay=20)
        page.wait_for_timeout(500)
        page.keyboard.press("Enter")
        return True
    except Exception:
        return False


def platform_error(text):
    low = text.lower()
    return next((s for s in ERROR_TEXT_SIGNS if s in low), None)


def wait_for_answer(page, question, timeout_s, platform, wait_s=None, typed=False):
    """Waits until an answer is on the page and has stopped changing.
    Returns (ok, wall) where wall is "captcha", "signin", "error" (the platform failed to answer:
    an error message, or - for a typed question - the page cleared the question again) or None."""
    deadline = time.time() + timeout_s
    base = len(body_text(page).replace(question, " "))
    last, stable, polls, seen_q = "", 0, 0, False
    while time.time() < deadline:
        page.wait_for_timeout(2500)
        polls += 1
        text = body_text(page)
        if polls % 4 == 0:
            dismiss_popups(page)
        rest = text.replace(question, " ")
        ready = rest.lower().count("billing") >= 5 or len(rest) - base >= 350
        if not ready:
            if typed and platform_error(text):    # typed platforms only (Gemini); others keep waiting
                return False, "error"
            if typed:
                if question in text:
                    seen_q = True
                elif seen_q and polls >= 3:      # question vanished: the page reset after a failed answer
                    return False, "error"
        wall = None if ready else detect_wall(page, text)
        if wall:
            if not wait_for_human(page, platform, wall, wait_s):
                return False, wall
            deadline = time.time() + timeout_s
            base, last, stable = 0, "", 0
            continue
        if ready and text == last:
            stable += 1
            if stable >= 4:                      # unchanged for ~10 seconds
                return True, None
        else:
            stable = 0
        last = text
    rest = last.replace(question, " ")
    return (rest.lower().count("billing") >= 5 or len(rest) - base >= 350), None


def read_one(ctx, platform, cfg, question):
    """Returns (data or None, problem or None, human_note)."""
    if cfg.get("us_context"):
        try:
            ctx.clear_cookies()              # Bing re-saves the PC's location after each answer
        except Exception:
            pass
    page = ctx.new_page()
    human = ""
    try:
        url = cfg["url"].format(q=quote_plus(question))
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4000)
        dismiss_popups(page)
        wall = detect_wall(page)
        hw = cfg.get("human_wait")
        if wall:
            if not wait_for_human(page, platform, wall, hw):
                return None, f"not readable ({'CAPTCHA not passed' if wall == 'captcha' else 'sign-in wall; not signed in'})", human
            human = "CAPTCHA passed by hand" if wall == "captcha" else "sign-in wall passed by hand"
            if cfg["mode"] == "url" and quote_plus(question) not in page.url \
                    and question.lower() not in body_text(page).lower():
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(4000)
        if "there are no results for this question" in body_text(page).lower():
            page.wait_for_timeout(3000)
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(4000)
        typed = False
        if cfg["mode"] == "type":
            try:
                page.wait_for_load_state("networkidle", timeout=15000)   # let the app finish starting
            except Exception:
                pass
            if not type_question(page, question):
                return None, "not readable (no question box found)", human
            typed = True
        ok, wall = wait_for_answer(page, question, 180 if typed else 50, platform, hw, typed=typed)
        if not ok and not typed and not wall and cfg.get("extract") != "aio":
            dismiss_popups(page)
            if type_question(page, question):
                ok, wall = wait_for_answer(page, question, 180, platform, hw, typed=True)
        tries = 0
        while not ok and wall == "error" and tries < cfg.get("retries", 0):
            tries += 1
            log(f"{platform}: the platform failed to answer ({platform_error(body_text(page)) or 'page reset'}); "
                f"retry {tries} of {cfg['retries']} in a fresh tab")
            page.close()
            time.sleep(10 * tries)
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(4000)
            dismiss_popups(page)
            if cfg["mode"] == "type":
                try:
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception:
                    pass
                if not type_question(page, question):
                    return None, "not readable (no question box found)", human
            ok, wall = wait_for_answer(page, question, 180, platform, hw, typed=cfg["mode"] == "type")
        if ok and any(s in body_text(page).lower() for s in ("sign up and repeat your request",)):
            ok, wall = False, "signin"                   # a "please sign up" reply is not an answer
        if ok and cfg.get("needs_question") and question.lower() not in body_text(page).lower():
            ok, wall = False, None                       # an empty home page is not an answer
        if not ok:
            if wall == "error":
                return None, (f"not readable (the platform failed to answer"
                              f"{f' after {tries + 1} tries' if tries else ''})"), human
            if wall:
                return None, "not readable (CAPTCHA not passed)" if wall == "captcha" else \
                    "not readable (sign-in wall; not signed in)", human
            return None, "not readable (no answer appeared within 3 minutes)", human
        if cfg.get("extract") == "aio":
            page.wait_for_timeout(6000)                  # the AI Overview box loads after the results
            for label in ("Show more", "Show all"):
                try:
                    loc = page.get_by_role("button", name=label, exact=True)
                    if loc.count() and loc.first.is_visible():
                        loc.first.click(timeout=2000)
                        page.wait_for_timeout(2500)
                        break
                except Exception:
                    pass
            ex = page.evaluate(AIO_JS)
            if not ex.get("found"):
                return ("", "", "", []), None, "no AI Overview shown for this search"
            doms = []
            for h in ex.get("hrefs", []):
                d = domain_of(h)
                if d and not any(d == o or d.endswith("." + o) for o in cfg["own"]) and d not in doms:
                    doms.append(d)
            return (ex["text"], ex["prose"], ex["chips"], doms), None, human
        prose, chips = [], []
        for fr in content_frames(page):
            try:
                ex = fr.evaluate(EXTRACT_JS)
                prose.append(ex["prose"])
                chips.append(ex["chips"])
            except Exception:
                pass
        return (body_text(page), " ".join(prose), " | ".join(chips), cited_domains(page, cfg["own"])), None, human
    except Exception as e:
        if "TargetClosed" in type(e).__name__ or "closed" in str(e).lower():
            raise
        if "net::" in str(e) or "Timeout" in type(e).__name__:
            return None, "not readable (page did not load - check the internet connection)", human
        return None, f"not readable (browser error: {type(e).__name__})", human
    finally:
        try:
            page.close()
        except Exception:
            pass


class Browsers:
    """Opens each platform in the right browser and profile; reopens it if it closes."""
    ARGS = ["--disable-blink-features=AutomationControlled", "--no-first-run"]

    def __init__(self, p):
        self.p, self.shared, self.open = p, None, {}

    def context(self, platform, cfg):
        if platform in self.open:
            return self.open[platform]
        geo = US_CONTEXT if cfg.get("us_context") else {}
        common = dict(headless=HEADLESS, args=self.ARGS, ignore_default_args=["--enable-automation"],
                      viewport={"width": 1366, "height": 900}, locale="en-US", **geo)
        if cfg["profile"]:
            d = PROFILES / cfg["profile"]
            d.mkdir(parents=True, exist_ok=True)
            try:
                ctx = self.p.chromium.launch_persistent_context(str(d), channel=cfg["browser"], **common)
            except Exception:
                if cfg["browser"] == "msedge":
                    raise RuntimeError("Microsoft Edge could not be opened")
                ctx = self.p.chromium.launch_persistent_context(str(d), **common)
        else:
            if self.shared is None or not self.shared.is_connected():
                kw = dict(headless=HEADLESS, args=self.ARGS, ignore_default_args=["--enable-automation"])
                try:
                    self.shared = self.p.chromium.launch(channel="chrome", **kw)
                except Exception:
                    self.shared = self.p.chromium.launch(**kw)
            ctx = self.shared.new_context(viewport={"width": 1366, "height": 900}, locale="en-US", **geo)
        try:
            ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
        except Exception:
            pass
        if cfg.get("us_context"):
            try:
                ctx.clear_cookies()          # forget any location Bing saved from earlier (Pakistan) visits
            except Exception:
                pass
        if cfg.get("warmup"):
            try:
                pg = ctx.new_page()
                pg.goto(cfg["warmup"], wait_until="domcontentloaded", timeout=30000)
                pg.wait_for_timeout(2500)
                dismiss_popups(pg)
                pg.close()
            except Exception:
                pass
        self.open[platform] = ctx
        return ctx

    def reset(self, platform):
        ctx = self.open.pop(platform, None)
        try:
            if ctx:
                ctx.close()
        except Exception:
            pass

    def close(self):
        for k in list(self.open):
            self.reset(k)
        try:
            if self.shared:
                self.shared.close()
        except Exception:
            pass


def signed_in(cfg):
    return bool(cfg.get("profile")) and (PROFILES / cfg["profile"] / ".signed-in").exists()


# --------------------------------------------------------------------------- output files

def write_csv(path, rows):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    for i in range(30):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if i == 0:
                log(f"*** {path.name} is open in another program (Excel?). Close it - retrying for 60 seconds...")
                beep()
            time.sleep(2)
    alt = path.with_name(path.stem + "-unsaved-copy.csv")
    tmp.replace(alt)
    log(f"*** Could not update {path.name}; results saved to {alt.name} instead")


def read_existing(path):
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        return {(r["question_no"], r["platform"]): r for r in csv.DictReader(f)}


def highlight(text, firms_found, firms):
    out = html.escape(text)
    out = re.sub(r"(?<![A-Za-z0-9])(bil[\s\-]?now(?:\.com)?)(?![A-Za-z0-9])",
                 r'<mark class="b">\1</mark>', out, flags=re.I)
    for display, pats in firms:
        if display in firms_found:
            for p in pats:
                out = p.sub(lambda m: f'<mark class="f">{m.group(0)}</mark>', out)
    return out


def write_evidence(path, entries, tag):
    css = ("body{font:14px/1.5 Segoe UI,Arial,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#172033}"
           "details{border:1px solid #dfe5ee;border-radius:10px;margin:8px 0;padding:8px 12px;background:#fff}"
           "summary{cursor:pointer;font-weight:600}.y{color:#126b49}.n{color:#687386}.r{color:#a33139}"
           "pre{white-space:pre-wrap;font:13px/1.5 Segoe UI,Arial,sans-serif;background:#f8f9fc;padding:10px;border-radius:8px}"
           "mark.b{background:#b9f0cf;font-weight:700}mark.f{background:#fff1b3}.meta{font-size:12px;color:#687386}")
    parts = [f"<!doctype html><meta charset=utf-8><title>AI reach evidence {tag}</title><style>{css}</style>",
             f"<h1>AI reach test evidence - {tag}</h1><p class=meta>Green = BilNow, yellow = firms from firms.txt. "
             "Text is the answer as read from the page (links and source chips included). "
             "Open a row to check it.</p>"]
    for e in entries:
        cls = {"Y": "y", "N": "n"}.get(e["named"], "r")
        verdict = {"Y": "BilNow named", "N": "BilNow not named"}.get(e["named"], e["notes"])
        parts.append(f"<details><summary>{html.escape(e['platform'])} · Q{e['q']} · "
                     f"<span class={cls}>{html.escape(verdict)}</span></summary>"
                     f"<p class=meta>{html.escape(e['question'])}<br>Read {e['time']} PKT · logged out: {e['lo']} · "
                     f"{html.escape(e['notes'])}<br>Firms: {html.escape(e['firms'] or '-')}<br>"
                     f"Cited domains: {html.escape(e['domains'] or '-')}</p><pre>{e['html']}</pre></details>")
    path.write_text("\n".join(parts), encoding="utf-8")


def trim_answer(text, question):
    i = text.find(question)
    return text[i:] if i >= 0 else text


def write_gaps(path, rows):
    """Every read answer where BilNow is not named: who is named instead and what is cited."""
    cols = ["question_no", "question", "platform", "firms_named_instead", "cited_domains", "notes"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            if r["bilnow_named (Y/N)"] == "N":
                w.writerow({"question_no": r["question_no"], "question": r["question"], "platform": r["platform"],
                            "firms_named_instead": r["firms_named"], "cited_domains": r["cited_domains"],
                            "notes": r["notes"]})


def append_combined(notes_path, rows, platforms, core_csv):
    """For the extended set: add a table for all questions (core Q1-12 + extended) when the core file exists."""
    if not core_csv.exists():
        return
    allrows = list(read_existing(core_csv).values()) + rows
    n = len({r["question_no"] for r in allrows})
    lines = ["", f"## Combined: named-of-{n} per platform (core {core_csv.name} + this file)", "",
             "| Platform | Named | Read | Not readable |", "|---|---|---|---|"]
    for p in platforms:
        pr = [r for r in allrows if r["platform"] == p]
        lines.append(f"| {p} | {sum(r['bilnow_named (Y/N)'] == 'Y' for r in pr)} of {n} | "
                     f"{sum(r['bilnow_named (Y/N)'] in ('Y', 'N') for r in pr)} | "
                     f"{sum(r['notes'].startswith('not readable') for r in pr)} |")
    with open(notes_path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def retryable(row, cfg):
    """A row worth asking again in a later pass: not read yet, or "not readable" for a reason that can
    pass (no answer, platform error, page/browser trouble, a sign-in wall that may lift). Never the
    platforms that always need a sign-in."""
    if cfg.get("login_required") or row.get("bilnow_named (Y/N)") in ("Y", "N"):
        return False
    notes = row.get("notes", "")
    return not notes or notes.startswith("not readable")


def pid_alive(pid):
    try:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True,
                             text=True, timeout=10).stdout
        return str(pid) in out
    except Exception:
        return True                                      # can't tell: play safe, treat as running


def take_run_lock(out):
    """Only one test at a time (scheduled + double-clicked runs would fight over the same browser
    profiles and results file). Returns False if another run is going; a stale lock is replaced."""
    import atexit
    import os
    lock = out / ".run.lock"
    if lock.exists():
        try:
            pid, since = lock.read_text(encoding="utf-8").split("|", 1)
        except Exception:
            pid, since = "0", "?"
        if pid.isdigit() and int(pid) != os.getpid() and pid_alive(int(pid)):
            log(f"*** Another AI reach test is already running (since {since} PKT). "
                "Not starting a second one; it will fill the missing rows itself.")
            return False
        log("Old run lock found (that run is no longer going); replacing it")
    lock.write_text(f"{os.getpid()}|{dt.datetime.now(PKT):%Y-%m-%d %H:%M}", encoding="utf-8")

    def release():
        try:
            if lock.read_text(encoding="utf-8").startswith(f"{os.getpid()}|"):
                lock.unlink()
        except Exception:
            pass
    atexit.register(release)
    return True


def run_analysis(csv_path):
    """Writes <file>-analysis.xlsx (reasons and fixes per gap). Never stops the run if it fails."""
    try:
        from analysis import write_analysis
        for p in write_analysis(csv_path):
            log(f"Analysis: {p}")
    except Exception as e:
        log(f"*** Analysis not written ({type(e).__name__}: {e}). Run: python analysis.py {csv_path.name}")


def write_notes(path, rows, platforms, started, finished, csv_name, ev_name):
    lines = [f"# AI reach test notes - {started.strftime('%d %b %Y')}", "",
             f"- File: {csv_name}",
             f"- Run: {started.strftime('%H:%M')} to {finished.strftime('%H:%M')} PKT",
             "- Method: automated read by ai_reach_test.py v3, logged out. Gemini, ChatGPT, Perplexity, Grok "
             "and Meta AI in fresh logged-out Chrome windows; Google AI Mode and AI Overviews in a saved "
             "never-signed-in Chrome profile (AI Overviews: only the AI Overview box is read); Copilot via "
             "Copilot Search in Bing (Edge). Claude and DeepSeek need a sign-in and are recorded not readable. "
             "The logged_out column shows each row's state.",
             "- Named = BilNow in the answer text. BilNow only in a link or source chip is a citation, "
             "not named. Any CAPTCHA or sign-in was done by a person, never by the script.",
             f"- Evidence (answer text with BilNow and firms highlighted): {ev_name}",
             "", f"## Named-of-{len({r['question_no'] for r in rows})} per platform (counted from the CSV)", "",
             "| Platform | Named | Read | Not readable | Not run | Logged out |",
             "|---|---|---|---|---|---|"]
    for p in platforms:
        pr = [r for r in rows if r["platform"] == p]
        named = sum(r["bilnow_named (Y/N)"] == "Y" for r in pr)
        read = sum(r["bilnow_named (Y/N)"] in ("Y", "N") for r in pr)
        nr = sum(r["notes"].startswith("not readable") for r in pr)
        lo = ", ".join(sorted({r["logged_out (Y/N)"] for r in pr if r["logged_out (Y/N)"]})) or "-"
        lines.append(f"| {p} | {named} of {len(pr)} | {read} | {nr} | {len(pr) - read - nr} | {lo} |")
    hits = [r for r in rows if r["bilnow_named (Y/N)"] == "Y"]
    cites = [r for r in rows if "cited as a source only" in r["notes"]]
    lines += ["", "## BilNow named", ""] + ([f"- {r['platform']} Q{r['question_no']} (position "
               f"{r['bilnow_position'] or '-'})" for r in hits] or ["- none"])
    lines += ["", "## BilNow cited as a source only (not named)", ""] + (
        [f"- {r['platform']} Q{r['question_no']}" for r in cites] or ["- none"])
    from collections import Counter
    gaps = [r for r in rows if r["bilnow_named (Y/N)"] == "N"]
    fc = Counter(f.strip() for r in gaps for f in r["firms_named"].split(";") if f.strip())
    dc = Counter(d.strip() for r in gaps for d in r["cited_domains"].split(";") if d.strip())
    lines += ["", f"## Gaps: {len(gaps)} read answers without BilNow (full list in the -gaps.csv file)", "",
              "Firms named most often where BilNow is missing:", ""]
    lines += [f"- {n} ({c})" for n, c in fc.most_common(15)] or ["- none"]
    lines += ["", "Domains cited most often where BilNow is missing (pitch / listing targets):", ""]
    lines += [f"- {d} ({c})" for d, c in dc.most_common(20)] or ["- none"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- setup mode

def setup_profiles():
    """Optional: opens the saved Edge window used for Copilot Search, e.g. to accept cookies."""
    from playwright.sync_api import sync_playwright
    print("\nThe Edge window used for Copilot Search in Bing will open.")
    print("You do NOT need to sign in - Copilot Search works logged out.")
    print("If you sign in there, Copilot rows will be recorded as logged_out = N.\n")
    with sync_playwright() as p:
        b = Browsers(p)
        cfg = PLATFORMS["Copilot"]
        ctx = b.context("Copilot", cfg)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.goto("https://www.bing.com/copilotsearch?q=medical+billing&setlang=en", wait_until="domcontentloaded")
        ans = input("When finished: are you signed in to a Microsoft account in that window? (y/n): ")
        marker = PROFILES / cfg["profile"] / ".signed-in"
        if ans.strip().lower().startswith("y"):
            marker.write_text(dt.datetime.now(PKT).isoformat(), encoding="utf-8")
        elif marker.exists():
            marker.unlink()
        b.close()
    print("Saved.")


# --------------------------------------------------------------------------- main

def main():
    global LOG_FILE
    ap = argparse.ArgumentParser(description="BilNow weekly AI reach test")
    ap.add_argument("--questions", help="e.g. 3-12 or 1,4,7 (default: all)")
    ap.add_argument("--platforms", help="comma list, e.g. Gemini,ChatGPT (default: all)")
    ap.add_argument("--out", default=str(HERE / "results"), help="output folder")
    ap.add_argument("--force", action="store_true", help="redo rows already filled today")
    ap.add_argument("--setup", action="store_true", help="open the saved profiles to sign in")
    ap.add_argument("--latest", action="store_true",
                    help="update the most recent CSV of this set instead of today's")
    ap.add_argument("--set", default="core", choices=list(SETS),
                    help="core = the 12 weekly questions; extended = Q13-Q50")
    ap.add_argument("--parallel", action="store_true", help="run every platform group at the same time")
    ap.add_argument("--part", help=argparse.SUPPRESS)      # internal: worker name in parallel mode
    ap.add_argument("--tag", help=argparse.SUPPRESS)       # internal: date tag shared by workers
    args = ap.parse_args()
    if args.setup:
        return setup_profiles()

    from playwright.sync_api import sync_playwright

    global LOG_PREFIX
    qset = SETS[args.set]
    questions, _file_platforms = load_questions(HERE / qset["file"])
    firms = load_firms(HERE / "firms.txt")
    order = list(PLATFORM_ORDER)
    file_platforms = order
    want_p = [s.strip().lower() for s in args.platforms.split(",")] if args.platforms else None
    want_q = parse_range(args.questions)

    started = dt.datetime.now(PKT)
    tag = file_tag(started)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pre = qset["prefix"]
    if args.tag:
        tag = args.tag
    elif args.latest:
        found = sorted(out.glob(f"{pre}-*.csv"), key=lambda f: f.stat().st_mtime)
        found = [f for f in found if not f.stem.endswith(("-gaps", "-unsaved-copy"))]
        if found:
            tag = found[-1].stem.replace(f"{pre}-", "")
    LOG_FILE = out / "run-log.txt"
    if not args.part and not take_run_lock(out):
        return
    csv_path = out / f"{pre}-{tag}.csv"
    notes_path = out / f"{pre}-{tag}-notes.md"
    gaps_path = out / f"{pre}-{tag}-gaps.csv"
    ev_path = out / f"{qset['ev']}-{tag}.html"
    main_ev_json = out / f".{qset['ev']}-{tag}.json"

    # ------------------------------------------------ parallel: start one worker per group, then merge
    if args.parallel and not args.part:
        groups = [g for g in WORKER_GROUPS
                  if not want_p or any(p.lower() in want_p for p in g)]
        log(f"Parallel {args.set} run ({len(questions)} questions) with {len(groups)} workers: "
            + " | ".join(", ".join(g) for g in groups))
        procs = []
        for g in groups:
            plist = [p for p in g if not want_p or p.lower() in want_p]
            cmd = [sys.executable, str(Path(__file__).resolve()), "--set", args.set, "--out", str(out),
                   "--platforms", ",".join(plist), "--part", re.sub(r"\W+", "_", plist[0]).lower(),
                   "--tag", tag]
            if args.force:
                cmd.append("--force")
            if args.questions:
                cmd += ["--questions", args.questions]
            procs.append(subprocess.Popen(cmd, cwd=str(HERE)))
            time.sleep(8)                                   # stagger the browser launches
        for pr in procs:
            pr.wait()
        rows = []
        existing = read_existing(csv_path)
        for no, q in questions:
            for p in order:
                rows.append(existing.get((str(no), p)) or
                            {c: "" for c in COLUMNS} | {"question_no": str(no), "question": q, "platform": p})
        index = {(r["question_no"], r["platform"]): r for r in rows}
        entries = json.loads(main_ev_json.read_text(encoding="utf-8")) if main_ev_json.exists() else []
        for part_csv in sorted((out / "parts").glob(f"{pre}-{tag}-*.csv")):
            for k, r in read_existing(part_csv).items():
                if k in index and r.get("read_time_pkt"):
                    index[k].update(r)
            pj = part_csv.with_suffix(".json")
            if pj.exists():
                for e in json.loads(pj.read_text(encoding="utf-8")):
                    entries = [x for x in entries if not (x["platform"] == e["platform"] and x["q"] == e["q"])]
                    entries.append(e)
        entries.sort(key=lambda x: (x["platform"], x["q"]))
        main_ev_json.write_text(json.dumps(entries), encoding="utf-8")
        write_csv(csv_path, rows)
        write_evidence(ev_path, entries, tag)
        write_gaps(gaps_path, rows)
        write_notes(notes_path, rows, order, started, dt.datetime.now(PKT), csv_path.name, ev_path.name)
        if args.set == "extended":
            append_combined(notes_path, rows, order, out / f"{SETS['core']['prefix']}-{tag}.csv")
        run_analysis(csv_path)
        log(f"Done (parallel). CSV: {csv_path}")
        log(f"Gaps: {gaps_path}")
        log(f"Evidence: {ev_path}")
        return

    main_csv = csv_path
    if args.part:                                          # worker: write its own part files
        LOG_PREFIX = f"[{args.part}] "
        (out / "parts").mkdir(exist_ok=True)
        csv_path = out / "parts" / f"{pre}-{tag}-{args.part}.csv"
        ev_json_part = csv_path.with_suffix(".json")

    existing = read_existing(main_csv) | (read_existing(csv_path) if args.part else {})
    rows = []
    for no, q in questions:
        for p in file_platforms or order:
            rows.append(existing.get((str(no), p)) or
                        {c: "" for c in COLUMNS} | {"question_no": str(no), "question": q, "platform": p})
    index = {(r["question_no"], r["platform"]): r for r in rows}
    ev_json = ev_json_part if args.part else main_ev_json
    try:
        entries = json.loads(ev_json.read_text(encoding="utf-8")) if ev_json.exists() else []
    except Exception:
        entries = []

    def add_entry(e):
        entries[:] = [x for x in entries if not (x["platform"] == e["platform"] and x["q"] == e["q"])]
        entries.append(e)
        entries.sort(key=lambda x: (x["platform"], x["q"]))
        ev_json.write_text(json.dumps(entries), encoding="utf-8")
        if not args.part:
            write_evidence(ev_path, entries, tag)

    write_csv(csv_path, rows)
    log(f"Writing {csv_path}")

    with sync_playwright() as p:
        b = Browsers(p)
        for platform in order:
            if want_p and platform.lower() not in want_p:
                continue
            cfg = PLATFORMS[platform]
            lo = "N" if signed_in(cfg) else "Y"
            walls_in_a_row = 0
            todo = [(no, q) for no, q in questions if not (want_q and no not in want_q)]
            for pass_no in range(1, RETRY_PASSES + 2):
                if pass_no > 1:                      # ask the missing rows again (fresh window)
                    todo = [(no, q) for no, q in todo if retryable(index[(str(no), platform)], cfg)]
                    if not todo:
                        break
                    log(f"{platform}: pass {pass_no} - asking {len(todo)} missing question(s) again "
                        f"after a {RETRY_COOLDOWN_S}s pause")
                    b.reset(platform)
                    time.sleep(RETRY_COOLDOWN_S)
                    walls_in_a_row = 0
                for no, q in todo:
                    row = index[(str(no), platform)]
                    if row["bilnow_named (Y/N)"] in ("Y", "N") and not args.force:
                        log(f"{platform} Q{no}: already read today, skipped")
                        continue
                    if cfg.get("login_required") or walls_in_a_row >= 2:
                        why = (cfg.get("nr_reason", "sign-in required; the test never signs in") if cfg.get("login_required")
                               else "sign-in wall on the last 2 questions; not signed in")
                        row.update({"read_time_pkt": dt.datetime.now(PKT).strftime("%Y-%m-%d %H:%M"),
                                    "logged_out (Y/N)": "Y", "bilnow_named (Y/N)": "", "bilnow_position": "",
                                    "firms_named": "", "cited_domains": "", "notes": f"not readable ({why})"})
                        log(f"{platform} Q{no}: not readable ({why})")
                        write_csv(csv_path, rows)
                        continue
                    log(f"{platform} Q{no}: asking")
                    result = problem = None
                    human = ""
                    for attempt in (1, 2):
                        try:
                            ctx = b.context(platform, cfg)
                            result, problem, human = read_one(ctx, platform, cfg, q)
                            break
                        except Exception as e:
                            b.reset(platform)
                            if attempt == 2 or isinstance(e, RuntimeError):
                                problem = f"not readable ({e if isinstance(e, RuntimeError) else 'browser window closed'})"
                            else:
                                log(f"{platform}: browser window closed, reopening")
                    if human == "sign-in wall passed by hand":
                        lo = "N"
                        if cfg["profile"]:
                            (PROFILES / cfg["profile"] / ".signed-in").write_text("by hand", encoding="utf-8")
                    row["read_time_pkt"] = dt.datetime.now(PKT).strftime("%Y-%m-%d %H:%M")
                    row["logged_out (Y/N)"] = lo
                    walls_in_a_row = walls_in_a_row + 1 if (problem and "sign-in" in problem) else 0
                    if result is None:
                        row.update({"bilnow_named (Y/N)": "", "bilnow_position": "", "firms_named": "",
                                    "cited_domains": "", "notes": problem + (f"; {human}" if human else "")})
                        log(f"{platform} Q{no}: {problem}")
                        add_entry(dict(platform=platform, q=no, question=q, named="", time=row["read_time_pkt"],
                                            lo=lo, notes=row["notes"], firms="", domains="", html=""))
                    else:
                        full, prose, chips, domains = result
                        named, cited, firms_found, pos = analyse(prose, chips, firms)
                        notes = ["auto-read"]
                        if cited and not named:
                            notes.append("BilNow cited as a source only, not named")
                        elif cited:
                            notes.append("BilNow also cited as a source")
                        if cfg.get("rownote"):
                            notes.append(cfg["rownote"])
                        if human == "no AI Overview shown for this search":
                            notes = ["auto-read", "no AI Overview shown for this search"]
                        elif human:
                            notes.append(human)
                        if lo == "N":
                            notes.append("signed-in read (indicative)")
                        if any(s in full.lower() for s in cfg.get("local_signs", [])):
                            notes.append("answer mentions the PC's location (Pakistan), not a US view (indicative)")
                        row.update({"bilnow_named (Y/N)": "Y" if named else "N", "bilnow_position": pos,
                                    "firms_named": "; ".join(firms_found),
                                    "cited_domains": "; ".join(domains[:25]), "notes": "; ".join(notes)})
                        log(f"{platform} Q{no}: BilNow named={row['bilnow_named (Y/N)']}"
                            f"{' (cited only)' if cited and not named else ''}, {len(firms_found)} firms, "
                            f"{len(domains)} domains")
                        add_entry(dict(platform=platform, q=no, question=q, named=row["bilnow_named (Y/N)"],
                                            time=row["read_time_pkt"], lo=lo, notes=row["notes"],
                                            firms=row["firms_named"], domains=row["cited_domains"],
                                            html=highlight(trim_answer(full, q), firms_found, firms)))
                    write_csv(csv_path, rows)
                    time.sleep(random.uniform(*cfg["gap"]))
            b.reset(platform)
        b.close()

    if args.part:
        log(f"Worker finished: {csv_path.name}")
        return
    write_gaps(gaps_path, rows)
    write_notes(notes_path, rows, file_platforms or order, started, dt.datetime.now(PKT),
                csv_path.name, ev_path.name)
    if args.set == "extended":
        append_combined(notes_path, rows, order, out / f"{SETS['core']['prefix']}-{tag}.csv")
    run_analysis(csv_path)
    log(f"Gaps: {gaps_path}")
    log(f"Done. CSV: {csv_path}")
    log(f"Evidence: {ev_path}")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    main()
