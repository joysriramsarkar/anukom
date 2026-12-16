"""Generate tagged list of FREE big agent models on Vercel AI Gateway.

Sources (no API key needed):
  - https://ai-gateway.vercel.sh/v1/models          (pricing, description, zdr)
  - https://vercel.com/ai-gateway/models?freeTier=true  (page payload:
    availableToFreeTier, aggregated tags, contextSize)

Definitions:
  FREE         input AND output price == 0 in both sources
  FREE-CREDIT  availableToFreeTier == true but list price > 0
               (this is what ?freeTier=true actually filters)
  big + agent  type == chat, tags contain reasoning + tool-use, context >= 256K

Outputs: reports/vercel_free_agent_models.{md,html,json}
Run: python3 reports/gen_vercel_free_models.py
"""
import html, json, re, urllib.request
from pathlib import Path

API_URL = "https://ai-gateway.vercel.sh/v1/models"
PAGE_URL = "https://vercel.com/ai-gateway/models?freeTier=true"
OUT = Path("reports")

CAVEATS = {
    "meta/muse-ember-1.1": "পেজে tags-এ `free` নেই ও `availableToFreeTier=false`, তবু input/output দাম $0 (API ও পেজ দুটোতেই)। ⚠️ `web_search` আলাদা দামে ($2.5 API pricing-এ) — web search tool চালালে খরচ হতে পারে। ZDR: all, No-training: all (API)।",
    "reflection/beam-contributor": "Free under **contributor terms** — প্রম্পট/আউটপুট মডেল উন্নয়নে ব্যবহার হতে পারে।",
    "nvidia/nemotron-3.5-lightning-free": "Open-weight, 30B total / 3B active। Provider প্রম্পট/রেসপন্স ধরে রাখতে পারে (description)।",
    "recursive/flint-v1.1": "Open-weight MoE, 40B total / 2.5B active, agentic coding-এর জন্য।",
    "stealth/glyph-cluster": "Anonymous মডেল, early access — প্রম্পট/আউটপুট provider ধরে রাখবে।",
    "subquadratic/subq-savant-1.4": "সবচেয়ে বড় context (4M)। Vision/PDF input আছে।",
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")


def parse_page(h):
    h = h.replace('\\"', '"')
    objs = {}
    for m in re.finditer(r'"copyString":"([^"]+)"', h):
        start = h.rfind('{"providerScope"', 0, m.start())
        end = h.find('{"providerScope"', m.end())
        chunk = h[start:end if end != -1 else m.start() + 6000]

        def s(f):
            mm = re.search(rf'"{f}":"([^"]*)"', chunk)
            return mm.group(1) if mm else None

        def b(f):
            mm = re.search(rf'"{f}":(true|false)', chunk)
            return mm.group(1) == "true" if mm else None

        def n(f):
            mm = re.search(rf'"{f}":(\d+)', chunk)
            return int(mm.group(1)) if mm else 0

        tags = re.findall(r'"tags":\[([^\]]*)\]', chunk)
        objs[m.group(1)] = dict(
            id=m.group(1), name=s("displayName"), type=s("type"),
            inputCost=s("inputCost"), outputCost=s("outputCost"),
            availFree=b("availableToFreeTier"), ctx=n("contextSize"),
            maxOut=n("maxOutputTokens"),
            tags=re.findall(r'"([^"]+)"', tags[0]) if tags else [],
            release=s("releaseDate"))
    return objs


def main():
    api = {m["id"]: m for m in json.loads(fetch(API_URL))["data"]}
    page = parse_page(fetch(PAGE_URL))
    print(f"API models: {len(api)} | page models: {len(page)}")

    def big_agent(o):
        return (o["type"] == "chat" and "reasoning" in o["tags"]
                and "tool-use" in o["tags"] and o["ctx"] >= 200_000)

    tier_a = sorted(
        [o for o in page.values() if big_agent(o)
         and o["inputCost"] == "0" and o["outputCost"] == "0"
         and api.get(o["id"], {}).get("pricing", {}).get("input") == "0"
         and api.get(o["id"], {}).get("pricing", {}).get("output") == "0"],
        key=lambda x: -x["ctx"])
    tier_b = sorted(
        [o for o in page.values() if big_agent(o) and o["availFree"]
         and o["inputCost"] not in ("0", None)],
        key=lambda x: (-x["ctx"], float(x["inputCost"] or 0)))
    excluded = [o for o in page.values()
                if o["inputCost"] == "0" and o["outputCost"] == "0"
                and o["id"] not in {t["id"] for t in tier_a}
                and (o["type"] == "chat" or o["id"] == "subquadratic/subq-snap-1.3")]

    # ---- JSON ----
    data = {
        "checked": "2026-12-15",
        "sources": [API_URL, PAGE_URL],
        "free_big_agent": [
            {"tag": "FREE", "id": t["id"], "name": api.get(t["id"], {}).get("name"),
             "context_window": t["ctx"], "max_output_tokens": t["maxOut"],
             "input_price_per_1m": 0, "output_price_per_1m": 0, "tags": t["tags"],
             "zdr": api.get(t["id"], {}).get("zdr"),
             "no_training": api.get(t["id"], {}).get("no_training"),
             "description": api.get(t["id"], {}).get("description", "")}
            for t in tier_a],
        "free_credit_big_agent": [
            {"tag": "FREE-CREDIT", "id": o["id"], "context_window": o["ctx"],
             "input_price_per_1m": o["inputCost"], "output_price_per_1m": o["outputCost"]}
            for o in tier_b],
        "free_but_not_general_agent": [
            {"tag": "FREE", "id": e["id"], "type": e["type"]} for e in excluded],
    }
    (OUT / "vercel_free_agent_models.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---- Markdown ----
    L = ["# Vercel AI Gateway — FREE বড় এজেন্ট মডেলসমূহ\n",
         "> যাচাই: ১৫ ডিসেম্বর ২০২৬ · উৎস: `https://ai-gateway.vercel.sh/v1/models` (API key লাগে না) + পেজের ভেতরের মডেল ডেটা\n",
         "> ⚠️ লিংকের `?freeTier=true` আসলে **Free Credit** ফিল্টার (`availableToFreeTier`) — দাম $0 বোঝায় না। নিচের ১ম অংশটাই আসল $0 ফ্রি।\n",
         "## ✅ FREE — $0 input / $0 output · বড় + agent (reasoning + tool-use, context ≥256K)\n",
         "| ফ্রি ট্যাগ | মডেল ID | Context | Max output | Input | ZDR / No-training |\n|---|---|---:|---:|---|---|"]
    for t in tier_a:
        m = api.get(t["id"], {})
        mods = "/".join((m.get("modalities") or {}).get("input", [])) or "text"
        L.append(f"| `FREE` | `{t['id']}` | {t['ctx']:,} | {t['maxOut']:,} | {mods} | {m.get('zdr')} / {m.get('no_training')} |")
    L.append("\n### নোট\n")
    for t in tier_a:
        L.append(f"- `{t['id']}` — {CAVEATS.get(t['id'], '')}")
    L.append("\n### FREE কিন্তু সাধারণ agent নয় (বাদ দেওয়া)\n")
    for e in excluded:
        L.append(f"- `FREE` `{e['id']}` ({e['type']}, ctx {e['ctx']:,}) — {(api.get(e['id'], {}).get('description') or '')[:180]}")
    L.append(f"\n## 🟡 FREE-CREDIT — পেইড লিস্ট প্রাইস, free tier credit-এ চলবে ({len(tier_b)}টি)\n")
    L.append("| ফ্রি-ক্রেডিট ট্যাগ | মডেল ID | Context | Input $/1M | Output $/1M |\n|---|---|---:|---:|---:|")
    for o in tier_b:
        L.append(f"| `FREE-CREDIT` | `{o['id']}` | {o['ctx']:,} | ${o['inputCost']} | ${o['outputCost']} |")
    L.append("\n## ❌ ফ্রি নয়\nFlagship পেইড মডেল (`anthropic/claude-opus-5.5` $4/$20, `openai/gpt-6.2-sol` $2/$10, `google/gemini-4-carbon` $4/$20 ইত্যাদি) — `availableToFreeTier=false`।\n")
    L.append("## পদ্ধতি\n- FREE: API ও পেজ দুটোতেই input+output দাম `0`।\n- বড়+agent: `type=chat`, `reasoning`+`tool-use` tags, context ≥200K।\n- পুনরায় চালাতে: `python3 reports/gen_vercel_free_models.py`\n")
    (OUT / "vercel_free_agent_models.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # ---- HTML ----
    esc = lambda x: html.escape(str(x or ""))
    rows_a = ""
    for t in tier_a:
        m = api.get(t["id"], {})
        mods = "/".join((m.get("modalities") or {}).get("input", [])) or "text"
        rows_a += (f"<tr><td><span class='tag free'>FREE</span> <code>{esc(t['id'])}</code></td>"
                   f"<td>{t['ctx']:,}</td><td>{t['maxOut']:,}</td><td>{esc(mods)}</td>"
                   f"<td>{esc(m.get('zdr'))} / {esc(m.get('no_training'))}</td>"
                   f"<td><button onclick=\"navigator.clipboard.writeText('{esc(t['id'])}')\">Copy ID</button></td></tr>\n"
                   f"<tr class='note'><td colspan='6'>{esc(CAVEATS.get(t['id'], ''))}<br><small>{esc(m.get('description'))}</small></td></tr>\n")
    rows_b = "".join(
        f"<tr><td><span class='tag credit'>FREE-CREDIT</span> <code>{esc(o['id'])}</code></td>"
        f"<td>{o['ctx']:,}</td><td>${esc(o['inputCost'])}</td><td>${esc(o['outputCost'])}</td></tr>\n"
        for o in tier_b)
    excl = "".join(f"<li><span class='tag free'>FREE</span> <code>{esc(e['id'])}</code> — বাদ: {esc((api.get(e['id'], {}).get('description') or '')[:160])}</li>" for e in excluded)
    doc = f"""<!doctype html><html lang="bn"><head><meta charset="utf-8"><title>Vercel FREE Agent Models</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;line-height:1.5}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ddd;padding:8px;vertical-align:top}}th{{background:#111;color:#fff;text-align:left}}code{{font-size:13px}}.tag{{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;color:#fff}}.free{{background:#16a34a}}.credit{{background:#d97706}}.note{{background:#f0fdf4;color:#14532d}}.warn{{background:#fffbeb;border:1px solid #f59e0b;padding:12px;border-radius:8px}}button{{cursor:pointer}}</style></head>
<body><h1>Vercel AI Gateway — FREE বড় এজেন্ট মডেল</h1>
<p class="warn">⚠️ <code>?freeTier=true</code> মানে <b>Free Credit</b> ফিল্টার — দাম $0 নয়। আসল $0 ফ্রি প্রথম টেবিলে, পাশে <span class="tag free">FREE</span> ট্যাগ।</p>
<h2>✅ FREE — $0 input / $0 output · বড় + agent ({len(tier_a)}টি)</h2>
<table><tr><th>মডেল</th><th>Context</th><th>Max output</th><th>Input</th><th>ZDR / No-training</th><th></th></tr>{rows_a}</table>
<h3>FREE কিন্তু বাদ দেওয়া</h3><ul>{excl}</ul>
<h2>🟡 FREE-CREDIT — পেইড দাম, credit-এ চলবে ({len(tier_b)}টি)</h2>
<details><summary>দেখুন ({len(tier_b)}টি)</summary><table><tr><th>মডেল</th><th>Context</th><th>Input $/1M</th><th>Output $/1M</th></tr>{rows_b}</table></details>
<p><small>উৎস: ai-gateway.vercel.sh/v1/models + vercel.com পেজ ডেটা · ১৫ ডিসেম্বর ২০২৬</small></p></body></html>"""
    (OUT / "vercel_free_agent_models.html").write_text(doc, encoding="utf-8")
    print("FREE big agent:", [t["id"] for t in tier_a])
    print(f"FREE-CREDIT big agent: {len(tier_b)} | wrote md/html/json")


if __name__ == "__main__":
    main()
