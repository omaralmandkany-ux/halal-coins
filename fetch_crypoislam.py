"""
يقرأ منشورات قناة كريبتو إسلام العامة (https://t.me/s/CrypoIslam)
ويستخرج منها اسم/رمز العملة وحكمها، ثم يحفظ النتيجة في coins.json
يعمل تلقائياً على GitHub Actions (خارج العراق) فلا يحتاج VPN.
"""
import html
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone

CHANNEL = "CrypoIslam"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "coins.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
MAX_PAGES = int(os.environ.get("MAX_PAGES", "500"))

LABEL_RE = re.compile(r"(اسم\s*(?:العملة|العمله|التوكن|المشروع|الرمز)|العملة\s*:|التوكن\s*:|المشروع\s*:|Coin\s*name|Token\s*name)", re.I)
VERDICT_LINE_RE = re.compile(r"(الحكم|حكمها|حكمه|الخلاصة)")
HARAM_RE = re.compile(r"(❌|⛔|🚫|غير\s*مباح|غير\s*جائز|لا\s*يجوز|محرم|محرّم|حرام|تحريم|ممنوع)")
DOUBT_RE = re.compile(r"(⚠️|⚠|شبهة|مشتبه|متوقف|التوقف|نتوقف|مكروه|غير\s*واضح|قيد\s*الدراسة)")
HALAL_RE = re.compile(r"(✅|☑️|✔️|مباح|جائز|يجوز|حلال|لا\s*بأس)")
SYM_RE = re.compile(r"(?<![A-Za-z0-9$])\$?([A-Z][A-Z0-9]{1,11}|[0-9][A-Z0-9]*[A-Z][A-Z0-9]*)(?![A-Za-z0-9])")
# أسماء مشهورة تُكتب أحياناً بدل الرمز
NAMES = {"BITCOIN": "BTC", "ETHEREUM": "ETH", "SOLANA": "SOL", "CARDANO": "ADA", "RIPPLE": "XRP",
         "POLKADOT": "DOT", "AVALANCHE": "AVAX", "LITECOIN": "LTC", "DOGECOIN": "DOGE", "TRON": "TRX",
         "CHAINLINK": "LINK", "POLYGON": "POL", "COSMOS": "ATOM", "STELLAR": "XLM", "TONCOIN": "TON",
         "SHIBA": "SHIB", "ARBITRUM": "ARB", "OPTIMISM": "OP", "FILECOIN": "FIL", "TETHER": "USDT",
         "UNISWAP": "UNI", "MONERO": "XMR", "KASPA": "KAS", "HEDERA": "HBAR", "ALGORAND": "ALGO",
         "APTOS": "APT", "NEAR": "NEAR", "SUI": "SUI", "PEPE": "PEPE", "BONK": "BONK", "FLOKI": "FLOKI"}

STOP = {"BSC", "BEP", "ERC", "TRC", "TRON", "TOKEN", "COIN", "THE", "AND", "PDF", "NFT", "DEFI",
        "CONTRACT", "NETWORK", "CHAIN", "MAINNET", "WEB", "DAO", "AI", "APP", "USD"}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ar,en"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa
            print("retry", url, e, file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    raise RuntimeError("failed " + url)


def html_to_text(h):
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"</(p|div|blockquote)>", "\n", h)
    h = re.sub(r"<[^>]+>", "", h)
    return html.unescape(h)


def parse_page(page):
    """يعيد [(رقم المنشور, النص)]"""
    posts = []
    parts = re.split(r'(?=<div class="tgme_widget_message_wrap)', page)
    for p in parts:
        m = re.search(r'data-post="[^"/]+/(\d+)"', p)
        if not m:
            continue
        t = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', p, re.S)
        posts.append((int(m.group(1)), html_to_text(t.group(1)) if t else ""))
    return posts


def verdict_of(text):
    lines = [l for l in text.split("\n") if VERDICT_LINE_RE.search(l)]
    zone = "\n".join(lines) if lines else ""
    if not zone:
        # بدون سطر "الحكم" نعتمد فقط على الرموز الواضحة في المنشور
        if "❌" in text: return "haram", ""
        if "✅" in text: return "halal", ""
        return None, ""
    note = re.sub(r"^[\s🔻▫️▪️•\-–:]+", "", lines[0]).strip()
    if HARAM_RE.search(zone): return "haram", note
    if DOUBT_RE.search(zone): return "doubt", note
    if HALAL_RE.search(zone): return "halal", note
    return None, note


def coin_of(text):
    """يستخرج (الرمز, الاسم) من سطر اسم العملة"""
    lines = [l.strip() for l in text.split("\n")]
    for i, l in enumerate(lines):
        if not LABEL_RE.search(l):
            continue
        after = LABEL_RE.split(l, maxsplit=1)[-1]
        after = re.sub(r"^[\s:：\-–🔻▫️▪️•]+", "", after).strip()
        region = after
        if len(after) < 2:
            # الاسم في السطر التالي
            nxt = [x for x in lines[i + 1:i + 3] if x]
            region = nxt[0] if nxt else ""
        region = re.sub(r"^[\s🔻▫️▪️•\-–:]+", "", region)
        if not region or re.search(r"0x[0-9a-fA-F]{6,}|T[1-9A-HJ-NP-Za-km-z]{30,}", region):
            continue
        name = region[:60]
        # 1) رمز بين قوسين  2) رمز يبدأ بـ $  3) أول كلمة بأحرف كبيرة  4) الاسم نفسه إن كان كلمة واحدة
        for w in re.findall(r"[A-Za-z]+", region):
            if w.upper() in NAMES:
                return NAMES[w.upper()], name
        cands = re.findall(r"\(([^)]{1,20})\)", region)
        for c in cands:
            m = SYM_RE.fullmatch(c.strip().upper()) if c.strip().upper().replace("$", "").isalnum() else None
            if m and m.group(1) not in STOP:
                return m.group(1), name
        m = re.search(r"\$([A-Za-z0-9]{2,12})", region)
        if m:
            return m.group(1).upper(), name
        for m in SYM_RE.finditer(region):
            if m.group(1) in NAMES: return NAMES[m.group(1)], name
            if m.group(1) not in STOP:
                return m.group(1), name
        words = re.findall(r"[A-Za-z0-9]+", region)
        if len(words) == 1 and 2 <= len(words[0]) <= 12:
            return words[0].upper(), name
    return None, None


def extract(post_id, text):
    if not text or len(text) > 3000:
        return None
    sym, name = coin_of(text)
    if not sym:
        return None
    s, note = verdict_of(text)
    if not s:
        return None
    n = name
    if note:
        n = f"{name} — {note}"
    return sym, {"s": s, "n": n[:250], "u": f"https://t.me/{CHANNEL}/{post_id}", "id": post_id}


def main():
    old = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    coins = old.get("coins", {})
    last = int(old.get("last_post", 0))

    dump = [] if os.environ.get("DUMP") else None
    if dump is not None: last = 0
    found, newest, before, pages = {}, last, None, 0
    while pages < MAX_PAGES:
        url = f"https://t.me/s/{CHANNEL}" + (f"?before={before}" if before else "")
        posts = parse_page(fetch(url))
        pages += 1
        if not posts:
            break
        ids = [p[0] for p in posts]
        newest = max(newest, max(ids))
        if dump is not None: dump.extend(posts)
        for pid, text in posts:
            if pid <= last:
                continue
            r = extract(pid, text)
            if r:
                sym, entry = r
                # الأحدث يغلب
                if sym not in found or found[sym]["id"] < pid:
                    found[sym] = entry
        lo = min(ids)
        if lo <= last + 1 or lo <= 1 or (before and lo >= before):
            break
        before = lo
        time.sleep(0.7)

    if dump is not None:
        with open("posts_dump.json", "w", encoding="utf-8") as f:
            json.dump(dump, f, ensure_ascii=False)
        print("dumped", len(dump)); return
    for sym, e in found.items():
        if sym not in coins or coins[sym].get("id", 0) <= e["id"]:
            coins[sym] = e

    out = {
        "source": f"https://t.me/{CHANNEL}",
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "last_post": newest,
        "count": len(coins),
        "coins": dict(sorted(coins.items())),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"pages={pages} new={len(found)} total={len(coins)} last_post={newest}")


if __name__ == "__main__":
    main()
