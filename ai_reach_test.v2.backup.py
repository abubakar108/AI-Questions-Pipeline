"""
BilNow weekly AI-reach test (v2).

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

Usage:
  python ai_reach_test.py                         full test
  python ai_reach_test.py --force                 redo rows already filled today
  python ai_reach_test.py --platforms Copilot,Perplexity --questions 1-12
  python ai_reach_test.py --setup                 open the saved profiles to sign in / set options
"""
import argparse
import csv
import datetime as dt
import html
import random
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlparse

HERE = Path(__file__).resolve().parent
PROFILES = HERE / "profiles"
PKT = dt.timezone(dt.timedelta(hours=5))
HUMAN_WAIT_S = 180          # how long to wait for you to pass a CAPTCHA or sign-in wall
HEADLESS = bool(__import__("os").environ.get("AIRT_HEADLESS"))  # testing only

COLUMNS = [
    "question_no", "question", "platform", "read_time_pkt", "logged_out (Y/N)",
    "bilnow_named (Y/N)", "bilnow_position", "firms_named", "cited_domains", "notes",
]

GOOGLE_OWN = ["google.com", "gstatic.com", "googleusercontent.com", "youtube.com",
              "googleapis.com", "google.com.pk", "blog.google", "withgoogle.com"]
PLATFORMS = {
    "Gemini": dict(url="https://gemini.google.com/app?hl=en", mode="type", browser="chrome",
                   profile=None, own=GOOGLE_OWN, gap=(5, 10)),
    "Google AI Mode": dict(url="https://www.google.com/search?udm=50&hl=en&q={q}", mode="url",
                           browser="chrome", profile="google", own=GOOGLE_OWN, gap=(15, 30),
                           warmup="https://www.google.com/?hl=en"),
    "ChatGPT": dict(url="https://chatgpt.com/?q={q}", mode="url", browser="chrome", profile=None,
                    own=["openai.com", "chatgpt.com", "oaistatic.com", "oaiusercontent.com"], gap=(5, 10)),
    # copilot.microsoft.com needs a sign-in since 31 Aug 2026; Copilot Search in Bing does not.
    "Copilot": dict(url="https://www.bing.com/copilotsearch?q={q}&FORM=CSSCOP", mode="url", browser="msedge",
                    profile="copilot", rownote="read via Copilot Search in Bing (copilot.microsoft.com needs sign-in)", own=["microsoft.com", "bing.com", "msn.com", "live.com",
                    "microsoftonline.com", "office.com", "cloud.microsoft"], gap=(6, 12)),
    "Perplexity": dict(url="https://www.perplexity.ai/search/new?q={q}", mode="url", browser="chrome",
                       profile=None, own=["perplexity.ai", "pplx.ai"], gap=(6, 12)),
}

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
                     "you've hit the free limit"]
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


def log(msg):
    stamp = dt.datetime.now(PKT).strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {msg}"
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


def wait_for_human(page, platform, kind):
    """Beeps, brings the window to the front and waits for you. Does nothing in the page."""
    what = "solve the CAPTCHA" if kind == "captcha" else "sign in yourself (or wait to skip)"
    log(f"*** ACTION NEEDED in the {platform} window: {what}. Waiting up to {HUMAN_WAIT_S} seconds...")
    try:
        page.bring_to_front()
    except Exception:
        pass
    beep()
    deadline = time.time() + HUMAN_WAIT_S
    while time.time() < deadline:
        time.sleep(2)
        try:
            if detect_wall(page) is None:
                log(f"{platform}: cleared, continuing in 5 seconds")
                time.sleep(5)
                return True
        except Exception:
            return False
    log(f"{platform}: not cleared within {HUMAN_WAIT_S // 60} minutes, skipping this question")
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


def wait_for_answer(page, question, timeout_s, platform):
    """Waits until an answer is on the page and has stopped changing. Returns (ok, wall)."""
    deadline = time.time() + timeout_s
    base = len(body_text(page).replace(question, " "))
    last, stable, polls = "", 0, 0
    while time.time() < deadline:
        page.wait_for_timeout(2500)
        polls += 1
        text = body_text(page)
        if polls % 4 == 0:
            dismiss_popups(page)
        rest = text.replace(question, " ")
        ready = rest.lower().count("billing") >= 5 or len(rest) - base >= 350
        wall = None if ready else detect_wall(page, text)
        if wall:
            if not wait_for_human(page, platform, wall):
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
    page = ctx.new_page()
    human = ""
    try:
        url = cfg["url"].format(q=quote_plus(question))
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4000)
        dismiss_popups(page)
        wall = detect_wall(page)
        if wall:
            if not wait_for_human(page, platform, wall):
                return None, f"not readable ({'CAPTCHA not passed' if wall == 'captcha' else 'sign-in wall; not signed in'} within {HUMAN_WAIT_S // 60} min)", human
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
            if not type_question(page, question):
                return None, "not readable (no question box found)", human
            typed = True
        ok, wall = wait_for_answer(page, question, 180 if typed else 50, platform)
        if not ok and not typed and not wall:
            dismiss_popups(page)
            if type_question(page, question):
                ok, wall = wait_for_answer(page, question, 180, platform)
        if not ok:
            if wall:
                return None, "not readable (CAPTCHA not passed)" if wall == "captcha" else \
                    "not readable (sign-in wall; not signed in)", human
            return None, "not readable (no answer appeared within 3 minutes)", human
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
        common = dict(headless=HEADLESS, args=self.ARGS, ignore_default_args=["--enable-automation"],
                      viewport={"width": 1366, "height": 900}, locale="en-US")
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
            ctx = self.shared.new_context(viewport={"width": 1366, "height": 900}, locale="en-US")
        try:
            ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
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
    return bool(cfg["profile"]) and (PROFILES / cfg["profile"] / ".signed-in").exists()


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


def write_notes(path, rows, platforms, started, finished, csv_name, ev_name):
    lines = [f"# AI reach test notes - {started.strftime('%d %b %Y')}", "",
             f"- File: {csv_name}",
             f"- Run: {started.strftime('%H:%M')} to {finished.strftime('%H:%M')} PKT",
             "- Method: automated read by ai_reach_test.py v2. Gemini and ChatGPT in a fresh logged-out "
             "Chrome profile; Google AI Mode in a saved logged-out Chrome profile; Copilot in Edge; "
             "Perplexity in a saved Chrome profile. The logged_out column shows each row's state.",
             "- Named = BilNow in the answer text. BilNow only in a link or source chip is a citation, "
             "not named. Any CAPTCHA or sign-in was done by a person, never by the script.",
             f"- Evidence (answer text with BilNow and firms highlighted): {ev_name}",
             "", "## Named-of-12 per platform (counted from the CSV)", "",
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
                    help="update the most recent ai-reach-test CSV instead of today's")
    args = ap.parse_args()
    if args.setup:
        return setup_profiles()

    from playwright.sync_api import sync_playwright

    questions, file_platforms = load_questions(HERE / "questions.csv")
    firms = load_firms(HERE / "firms.txt")
    order = [p for p in PLATFORMS if p in file_platforms] or list(PLATFORMS)
    want_p = [s.strip().lower() for s in args.platforms.split(",")] if args.platforms else None
    want_q = parse_range(args.questions)

    started = dt.datetime.now(PKT)
    tag = file_tag(started)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.latest:
        found = sorted(out.glob("ai-reach-test-*.csv"), key=lambda f: f.stat().st_mtime)
        found = [f for f in found if not f.name.endswith("-notes.csv")]
        if found:
            tag = found[-1].stem.replace("ai-reach-test-", "")
    LOG_FILE = out / "run-log.txt"
    csv_path = out / f"ai-reach-test-{tag}.csv"
    notes_path = out / f"ai-reach-test-{tag}-notes.md"
    ev_path = out / f"evidence-{tag}.html"

    existing = read_existing(csv_path)
    rows = []
    for no, q in questions:
        for p in file_platforms or order:
            rows.append(existing.get((str(no), p)) or
                        {c: "" for c in COLUMNS} | {"question_no": str(no), "question": q, "platform": p})
    index = {(r["question_no"], r["platform"]): r for r in rows}
    ev_json = out / f".evidence-{tag}.json"
    try:
        import json
        entries = json.loads(ev_json.read_text(encoding="utf-8")) if ev_json.exists() else []
    except Exception:
        entries = []

    def add_entry(e):
        entries[:] = [x for x in entries if not (x["platform"] == e["platform"] and x["q"] == e["q"])]
        entries.append(e)
        entries.sort(key=lambda x: (x["platform"], x["q"]))
        import json
        ev_json.write_text(json.dumps(entries), encoding="utf-8")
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
            for no, q in questions:
                if want_q and no not in want_q:
                    continue
                row = index[(str(no), platform)]
                if row["bilnow_named (Y/N)"] in ("Y", "N") and not args.force:
                    log(f"{platform} Q{no}: already read today, skipped")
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
                    if human:
                        notes.append(human)
                    if lo == "N":
                        notes.append("signed-in read (indicative)")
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

    write_notes(notes_path, rows, file_platforms or order, started, dt.datetime.now(PKT),
                csv_path.name, ev_path.name)
    log(f"Done. CSV: {csv_path}")
    log(f"Evidence: {ev_path}")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    main()
