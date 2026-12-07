"""
BilNow AI reach test - rule-based gap analysis.

Reads one results CSV (ai-reach-test-<date>.csv or ai-reach-extended-<date>.csv) and writes
<same name>-analysis.xlsx beside it, with four tabs:

    Summary      named-of-N per platform, top competitors, top actions
    Actions      one row per fix, ranked by how many missed answers it covers
    Analysis     every question x platform: result, why BilNow lost (or won), what to do
    Competitors  who is named instead of BilNow, where, and whether their own site is cited

Reasons come from fixed rules over what the run already records (BilNow named / position /
firms named / cited domains). Nothing is sent anywhere; no AI call is made.
If openpyxl is not installed, the same tables are written as -analysis-*.csv files instead.

Usage:
    python analysis.py results/ai-reach-test-30nov.csv
    python analysis.py                      newest results file in results/
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ------------------------------------------------------------------ domain types

DIRECTORIES = {
    "g2.com", "capterra.com", "goodfirms.co", "clutch.co", "softwareadvice.com", "getapp.com",
    "trustradius.com", "trustpilot.com", "gartner.com", "themanifest.com", "designrush.com",
    "upcity.com", "sortlist.com", "selecthub.com", "softwaresuggest.com", "softwareworld.co",
    "bbb.org", "yelp.com", "glassdoor.com", "indeed.com", "crunchbase.com", "klasresearch.com",
    "sourceforge.net", "slashdot.org", "expertise.com", "bestcompanies.com", "featuredcustomers.com",
    "itfirms.co", "topdevelopers.co", "goodfirms.com",
}
COMMUNITY = {
    "reddit.com", "quora.com", "linkedin.com", "youtube.com", "facebook.com", "medium.com",
    "x.com", "twitter.com", "instagram.com", "tiktok.com", "substack.com",
}
PLATFORM_OWN = {
    "google.com", "gstatic.com", "googleusercontent.com", "googleapis.com", "google.com.pk",
    "blog.google", "withgoogle.com", "gemini.google", "gemini.google.com", "g.co", "goo.gl",
    "support.google.com", "bing.com", "microsoft.com", "msn.com", "openai.com", "chatgpt.com",
    "perplexity.ai", "x.ai", "grok.com", "meta.ai", "anthropic.com", "claude.ai", "deepseek.com",
}
# A cited site whose name contains one of these is taken to be another billing company's own blog
# (not in firms.txt): pitching it is pointless, so the fix is a better BilNow page instead.
VENDOR_WORDS = ("billing", "rcm", "claim", "coding", "coders", "mso", "revenuecycle")
TYPE_LABEL = {
    "bilnow": "BilNow site", "directory": "Directory / review site", "competitor": "Competitor's own site",
    "vendor": "Other billing company's blog",
    "community": "Forum / social", "publisher": "Article / blog", "platform": "AI platform's own link",
}

APPROVER = {
    "Listing": "Faisal (anything public)",
    "Pitch": "Faisal (speaks for BilNow)",
    "Page": "Faisal + site owner (site change)",
    "Reply": "Faisal (anything public)",
    "Watch": "-",
}


def base_domain(d):
    d = d.strip().lower()
    d = re.sub(r"^https?://", "", d).split("/")[0]
    return d[4:] if d.startswith("www.") else d


def in_set(d, s):
    return any(d == x or d.endswith("." + x) for x in s)


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def load_firms(path=HERE / "firms.txt"):
    """{display name: [normalized spellings]}"""
    firms = {}
    if not path.exists():
        return firms
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        names = [n.strip() for n in line.split("|") if n.strip()]
        firms[names[0]] = [norm(n) for n in names if len(norm(n)) >= 4]
    return firms


def classify(domain, firms):
    """(type, firm or '') for one cited domain."""
    d = base_domain(domain)
    if not d:
        return "platform", ""
    if "bilnow" in d:
        return "bilnow", ""
    if in_set(d, PLATFORM_OWN):
        return "platform", ""
    if in_set(d, DIRECTORIES):
        return "directory", ""
    if in_set(d, COMMUNITY):
        return "community", ""
    stem = norm(d.split(".")[-2] if d.count(".") >= 1 else d)
    for firm, spellings in firms.items():
        if any(sp and (sp == stem or (len(sp) >= 6 and sp in stem)) for sp in spellings):
            return "competitor", firm
    if any(w in stem for w in VENDOR_WORDS):
        return "vendor", ""
    return "publisher", ""


def split(v):
    return [x.strip() for x in (v or "").split(";") if x.strip()]


# ------------------------------------------------------------------ per-row rules

def result_of(r):
    named = r.get("bilnow_named (Y/N)", "")
    notes = r.get("notes", "")
    if named == "Y":
        try:
            pos = int(r.get("bilnow_position") or 0)
        except ValueError:
            pos = 0
        return "Win" if 1 <= pos <= 3 or pos == 0 else "Named, buried"
    if named == "N":
        if "no AI Overview shown" in notes:
            return "No AI answer"
        if "cited as a source only" in notes:
            return "Cited only"
        return "Gap"
    if notes.startswith("not readable"):
        return "Not readable"
    return "Not run"


def analyse_row(r, firms):
    """Returns dict with result, reasons (list), fixes (list of (type, target, text))."""
    res = result_of(r)
    q = r.get("question", "")
    competitors = [f for f in split(r.get("firms_named")) if "bilnow" not in norm(f)]
    domains = [base_domain(d) for d in split(r.get("cited_domains"))]
    typed = [(d, *classify(d, firms)) for d in domains]
    by_type = defaultdict(list)
    for d, t, f in typed:
        if d not in by_type[t]:
            by_type[t].append(d)
    comp_sites = sorted({f for _, t, f in typed if t == "competitor"})
    reasons, fixes = [], []

    if res in ("Not readable", "Not run", "No AI answer"):
        return dict(result=res, reasons=[], fixes=[], competitors=competitors, by_type=by_type,
                    comp_sites=comp_sites)

    if res == "Win":
        reasons.append(f"BilNow named at position {r.get('bilnow_position') or '-'}")
        if by_type["bilnow"]:
            reasons.append("bilnow.com is one of the cited sources")
        fixes.append(("Watch", q, "Keep this: re-check next run; don't change the page that wins it"))
        return dict(result=res, reasons=reasons, fixes=fixes, competitors=competitors, by_type=by_type,
                    comp_sites=comp_sites)

    if res == "Named, buried":
        reasons.append(f"BilNow named but low (position {r.get('bilnow_position')} of "
                       f"{len(competitors) + 1})")
    if res == "Cited only":
        reasons.append("The AI read bilnow.com but did not name BilNow in its answer")
        fixes.append(("Page", q, "Make the cited BilNow page answer this question in its first lines "
                                 "and say plainly what BilNow is (a medical billing company for small practices)"))

    if not domains or all(t == "platform" for _, t, _ in typed):
        reasons.append("No outside sources shown: the answer comes from the model's own memory of "
                       "which firms are well known")
        fixes.append(("Watch", "brand mentions", "Long game: more listings and list-article mentions so "
                                                  "the model learns BilNow; no single page fixes this one"))
    if by_type["directory"]:
        reasons.append("Leans on directories BilNow is weak on: " + ", ".join(by_type["directory"]))
        for d in by_type["directory"]:
            fixes.append(("Listing", d, f"Get a complete BilNow profile and genuine reviews on {d} "
                                        "(never offer anything for a review)"))
    if by_type["publisher"]:
        reasons.append("A third-party article picks the firms: " + ", ".join(by_type["publisher"][:5]))
        for d in by_type["publisher"]:
            fixes.append(("Pitch", d, f"Pitch {d} to add BilNow to the article the AI cited"))
    rivals = comp_sites + by_type["vendor"]
    if comp_sites:
        reasons.append("Competitor's own page answers this question: " + ", ".join(comp_sites))
    if by_type["vendor"]:
        reasons.append("Other billing companies' blogs answer it: " + ", ".join(by_type["vendor"][:5]))
    if rivals:
        fixes.append(("Page", q, f"Write or sharpen a BilNow page that answers \"{q}\" directly "
                                 f"(competing with {', '.join(rivals[:4])})"))
    if by_type["community"]:
        reasons.append("Forum / social threads used: " + ", ".join(by_type["community"]))
        for d in by_type["community"]:
            fixes.append(("Reply", d, f"Draft an honest, helpful answer on {d} for approval (no sends without a go)"))
    if res == "Named, buried" and domains:
        fixes.append(("Watch", q, "Get BilNow onto the sources this answer cites (see Listing/Pitch rows)"))
    if competitors and not reasons:
        reasons.append("Competitors named without a clear source")
    return dict(result=res, reasons=reasons, fixes=fixes, competitors=competitors, by_type=by_type,
                comp_sites=comp_sites)


# ------------------------------------------------------------------ build tables

def build(rows, firms):
    platforms = list(dict.fromkeys(r["platform"] for r in rows))
    n_q = len({r["question_no"] for r in rows})
    analysed = [(r, analyse_row(r, firms)) for r in rows]

    summary = []
    for p in platforms:
        pr = [a for r, a in analysed if r["platform"] == p]
        cnt = Counter(a["result"] for a in pr)
        read = sum(cnt[k] for k in ("Win", "Named, buried", "Cited only", "Gap", "No AI answer"))
        summary.append([p, cnt["Win"] + cnt["Named, buried"], n_q, cnt["Win"], cnt["Named, buried"],
                        cnt["Cited only"], cnt["Gap"], cnt["No AI answer"], read, cnt["Not readable"]])

    analysis = []
    for r, a in analysed:
        if a["result"] in ("Not run",):
            continue
        analysis.append([
            int(r["question_no"]) if r["question_no"].isdigit() else r["question_no"],
            r["question"], r["platform"], a["result"], r.get("bilnow_position", ""),
            "; ".join(a["competitors"]), a["competitors"][0] if a["competitors"] else "",
            "; ".join(f"{TYPE_LABEL[t]}: {len(v)}" for t, v in a["by_type"].items() if v and t != "platform"),
            "\n".join("- " + x for x in a["reasons"]),
            "\n".join(f"- [{t}] {txt}" for t, _, txt in a["fixes"]),
        ])

    # actions: aggregate fixes by (type, target)
    agg = {}
    for r, a in analysed:
        if a["result"] not in ("Gap", "Cited only", "Named, buried"):
            continue
        seen = set()
        for t, target, txt in a["fixes"]:
            k = (t, target)
            if t == "Watch" or k in seen:
                continue
            seen.add(k)
            e = agg.setdefault(k, dict(text=txt, qs=set(), ps=set(), n=0))
            e["n"] += 1
            e["qs"].add(r["question_no"])
            e["ps"].add(r["platform"])
    actions = sorted(agg.items(), key=lambda kv: (-kv[1]["n"], kv[0][0], kv[0][1]))
    actions = [[i + 1, t, target, e["text"], e["n"],
                ", ".join(f"Q{q}" for q in sorted(e["qs"], key=lambda x: int(x) if x.isdigit() else 0)),
                ", ".join(sorted(e["ps"])), APPROVER[t]]
               for i, ((t, target), e) in enumerate(actions)]

    # competitors
    comp = defaultdict(lambda: dict(gap=0, total=0, qs=set(), ps=set(), own=0, top=0))
    for r, a in analysed:
        if a["result"] in ("Not readable", "Not run", "No AI answer"):
            continue
        lost = a["result"] in ("Gap", "Cited only")
        for i, f in enumerate(a["competitors"]):
            c = comp[f]
            c["total"] += 1
            if lost:
                c["gap"] += 1
                c["qs"].add(r["question_no"])
                c["ps"].add(r["platform"])
            if i == 0:
                c["top"] += 1
        for f in a["comp_sites"]:
            comp[f]["own"] += 1
    competitors = sorted(comp.items(), key=lambda kv: (-kv[1]["gap"], -kv[1]["total"], kv[0]))
    competitors = [[f, c["gap"], c["total"], c["top"], c["own"],
                    ", ".join(f"Q{q}" for q in sorted(c["qs"], key=lambda x: int(x) if x.isdigit() else 0)),
                    ", ".join(sorted(c["ps"])),
                    "Has its own page the AI cites: compete with a BilNow page" if c["own"] else
                    "Wins through third-party sources: get BilNow onto the same lists"]
                   for f, c in competitors]
    return dict(summary=summary, analysis=analysis, actions=actions, competitors=competitors, n_q=n_q)


HEADERS = {
    "summary": ["Platform", "BilNow named", "Questions", "Win (top 3)", "Named, buried", "Cited only",
                "Gap", "No AI answer", "Read", "Not readable"],
    "actions": ["Rank", "Type", "Target", "What to do", "Missed answers it covers", "Questions",
                "Platforms", "Needs a go from"],
    "analysis": ["Q", "Question", "Platform", "Result", "BilNow position", "Firms named",
                 "Top firm", "Sources by type", "Why", "What to do"],
    "competitors": ["Firm", "Named where BilNow missing", "Named in total", "Named first",
                    "Own site cited", "Questions lost to them", "Platforms", "How they win"],
}


# ------------------------------------------------------------------ writers

def write_xlsx(path, t, source_name):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    head_fill = PatternFill("solid", fgColor="1F3A5F")
    head_font = Font(bold=True, color="FFFFFF")
    fills = {"Win": "C6EFCE", "Named, buried": "FFEB9C", "Cited only": "FCE4D6", "Gap": "F4CCCC",
             "No AI answer": "EDEDED", "Not readable": "EDEDED"}
    wb = Workbook()

    def sheet(ws, key, rows, widths, wrap_cols=()):
        ws.append(HEADERS[key])
        for c in ws[1]:
            c.fill, c.font = head_fill, head_font
            c.alignment = Alignment(vertical="center", wrap_text=True)
        for r in rows:
            ws.append(r)
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(vertical="top", wrap_text=c.column in wrap_cols)
        ws.freeze_panes = "A2"
        if rows:
            ws.auto_filter.ref = ws.dimensions

    ws = wb.active
    ws.title = "Summary"
    ws.append([f"BilNow AI reach - gap analysis ({source_name})"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append(["Rule-based: reasons come from the sources each AI cited. Check the evidence HTML before acting. "
               "Every action that is public or speaks for BilNow needs Faisal's go."])
    ws.append([])
    start = ws.max_row + 1
    ws.append(HEADERS["summary"])
    for r in t["summary"]:
        ws.append(r)
    for c in ws[start]:
        c.fill, c.font = head_fill, head_font
    ws.append([])
    ws.append(["Top competitors where BilNow is missing"])
    ws.cell(ws.max_row, 1).font = Font(bold=True)
    for r in t["competitors"][:10]:
        ws.append([r[0], r[1]])
    ws.append([])
    ws.append(["Top actions (full list on the Actions tab)"])
    ws.cell(ws.max_row, 1).font = Font(bold=True)
    for r in t["actions"][:10]:
        ws.append([f"{r[0]}. [{r[1]}] {r[3]}", r[4]])
    for col, w in zip("ABCDEFGHIJ", (60, 14, 11, 12, 15, 12, 8, 14, 8, 13)):
        ws.column_dimensions[col].width = w

    sheet(wb.create_sheet("Actions"), "actions", t["actions"], (6, 9, 30, 70, 12, 22, 30, 28), {4, 6, 7})
    ws = wb.create_sheet("Analysis")
    sheet(ws, "analysis", t["analysis"], (5, 40, 18, 14, 9, 35, 16, 26, 55, 70), {2, 6, 8, 9, 10})
    for row in ws.iter_rows(min_row=2):
        col = fills.get(row[3].value)
        if col:
            row[3].fill = PatternFill("solid", fgColor=col)
    sheet(wb.create_sheet("Competitors"), "competitors", t["competitors"], (26, 12, 10, 10, 10, 30, 40, 50),
          {6, 7, 8})

    tmp = path.with_name(path.stem + ".tmp.xlsx")
    wb.save(tmp)
    try:
        tmp.replace(path)
    except PermissionError:
        alt = path.with_name(path.stem + "-unsaved-copy.xlsx")
        tmp.replace(alt)
        return alt
    return path


def write_csvs(base, t):
    out = []
    for key in ("summary", "actions", "analysis", "competitors"):
        p = base.with_name(f"{base.stem}-{key}.csv")
        with open(p, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(HEADERS[key])
            w.writerows(t[key])
        out.append(p)
    return out


def write_analysis(results_csv):
    """Called by ai_reach_test.py after each run. Returns the file(s) written."""
    results_csv = Path(results_csv)
    with open(results_csv, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    t = build(rows, load_firms())
    base = results_csv.with_name(results_csv.stem + "-analysis.xlsx")
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        return write_csvs(base, t)
    return [write_xlsx(base, t, results_csv.name)]


def newest_results(folder=HERE / "results"):
    files = [p for p in folder.glob("ai-reach-*.csv")
             if not re.search(r"-(gaps|analysis.*|unsaved-copy)\.csv$", p.name)]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else newest_results()
    if not src or not src.exists():
        sys.exit("No results CSV found. Usage: python analysis.py results/ai-reach-test-<date>.csv")
    for p in write_analysis(src):
        print(f"Analysis: {p}")
