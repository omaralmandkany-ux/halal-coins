"""
يقرأ منشورات قناة كريبتو إسلام العامة (https://t.me/s/CrypoIslam)
ويستخرج منها رمز العملة وحكمها، ثم يحفظ النتيجة في coins.json

القناة تنشر الحكم بطريقتين:
  1) نصاً:   Kaspa / KAS / الحكم: مباح / Judgement: Permitted
  2) بطاقة صورة: النص فيه الاسم والرمز فقط، والحكم في مربع ملون داخل الصورة
     (أخضر = مباح، أحمر = غير مباح، برتقالي = فيه شبهة)
يعمل تلقائياً على GitHub Actions (خارج العراق) فلا يحتاج VPN.
"""
import colorsys
import html
import io
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone

try:
    from PIL import Image
except ImportError:  # بدون Pillow نكتفي بالأحكام المكتوبة نصاً
    Image = None

CHANNEL = "CrypoIslam"
BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "coins.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
MAX_PAGES = int(os.environ.get("MAX_PAGES", "600"))
FULL = bool(os.environ.get("FULL"))  # إعادة قراءة القناة كاملة

LABELS = {"halal": "مباح", "haram": "غير مباح", "doubt": "فيه شبهة"}

NAMES = {"BITCOIN": "BTC", "ETHEREUM": "ETH", "SOLANA": "SOL", "CARDANO": "ADA", "RIPPLE": "XRP",
         "POLKADOT": "DOT", "AVALANCHE": "AVAX", "LITECOIN": "LTC", "DOGECOIN": "DOGE", "TRON": "TRX",
         "CHAINLINK": "LINK", "POLYGON": "POL", "COSMOS": "ATOM", "STELLAR": "XLM", "TONCOIN": "TON",
         "ARBITRUM": "ARB", "OPTIMISM": "OP", "FILECOIN": "FIL", "TETHER": "USDT", "UNISWAP": "UNI",
         "MONERO": "XMR", "KASPA": "KAS", "HEDERA": "HBAR", "ALGORAND": "ALGO", "APTOS": "APT"}
STOP = {"BSC", "BEP", "BEP20", "ERC", "ERC20", "TRC", "TRC20", "TRON", "TOKEN", "COIN", "THE", "AND",
        "PDF", "NFT", "DEFI", "DAO", "AI", "APP", "USD", "NEW", "HALAL", "HARAM", "HTTPS", "HTTP", "WWW"}


# ---------------------------------------------------------------- تحميل
def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ar,en"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
                return data if binary else data.decode("utf-8", "replace")
        except Exception as e:  # noqa
            print("retry", url[:80], e, file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    return None


def html_to_text(h):
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"</(p|div|blockquote)>", "\n", h)
    h = re.sub(r"<[^>]+>", "", h)
    return html.unescape(h)


def parse_page(page):
    """يعيد [(رقم المنشور, النص, رابط أول صورة)]"""
    posts = []
    for p in re.split(r'(?=<div class="tgme_widget_message_wrap)', page):
        m = re.search(r'data-post="[^"/]+/(\d+)"', p)
        if not m:
            continue
        t = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', p, re.S)
        img = re.search(r'tgme_widget_message_photo_wrap[^>]*background-image:url\(\'([^\']+)\'\)', p)
        posts.append((int(m.group(1)), html_to_text(t.group(1)) if t else "", img.group(1) if img else None))
    return posts


# ---------------------------------------------------------------- الحكم
def verdict_from_text(text):
    m = re.search(r"Judge?ment\s*[:：]\s*([^\n]+)", text, re.I)
    if m:
        v = m.group(1).lower()
        if "not" in v: return "haram"
        if "suspic" in v or "doubt" in v: return "doubt"
        if "permit" in v: return "halal"
    m = re.search(r"(?:ملخص|خلاصة)?\s*الحكم\s*[:：]?\s*([^\n]{0,40})", text)
    if m:
        zone = m.group(0)
        if re.search(r"❌|غير\s*مباح|غير\s*جائز|لا\s*يجوز|محرم|حرام", zone): return "haram"
        if re.search(r"⚠|شبهة|مشتبه|متوقف", zone): return "doubt"
        if re.search(r"✅|مباح|جائز|حلال", zone): return "halal"
    return None


def verdict_from_image(url):
    """يقرأ لون مربع الحكم في بطاقة القناة"""
    if not Image or not url:
        return None
    data = get(url, binary=True)
    if not data:
        return None
    try:
        im = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:  # noqa
        return None
    W, H = im.size
    if W < 500 or abs(W - H) > W * 0.05:  # بطاقات القناة مربعة
        return None
    votes = {"halal": 0, "haram": 0, "doubt": 0}
    total = 0
    for x in range(25, 90, 5):
        for y in (39, 41, 60, 70, 74):
            r, g, b = im.getpixel((int(W * x / 100), int(H * y / 100)))
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            total += 1
            if s < 0.45 or v < 0.45:
                continue
            h *= 360
            if 90 <= h <= 135: votes["halal"] += 1
            elif h >= 345 or h <= 10: votes["haram"] += 1
            elif 22 <= h <= 50: votes["doubt"] += 1
    best = max(votes, key=votes.get)
    return best if votes[best] >= total * 0.6 else None


# ---------------------------------------------------------------- الرمز
TOKEN_RE = re.compile(r"^[$#]?([A-Za-z0-9]{1,14})\.?$")


def symbol_from_lines(text):
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    lines = [l for l in lines if not l.startswith("#تحديث") and re.search(r"[A-Za-z0-9]", l)
             and not re.search(r"الحكم|Judge?ment|http|t\.me", l, re.I)][:3]
    if not lines:
        return None, None
    # $SYM صريح
    for l in lines:
        m = re.fullmatch(r"\$([A-Za-z0-9]{1,14})", l)
        if m:
            other = [x for x in lines if not x.startswith(("$", "#"))]
            return m.group(1).upper(), (other[0] if other else m.group(1))
    single = []
    for l in lines[:2]:
        m = TOKEN_RE.match(l)
        if m:
            single.append(m.group(1))
    caps = [s for s in single if s == s.upper() and re.search(r"[A-Z]", s) and s.upper() not in STOP]
    name = lines[0]
    if caps:
        sym = caps[-1]
        if len(caps) == 2 and len(caps[0]) < len(caps[1]):
            sym = caps[0]
        others = [l for l in lines[:2] if l.strip("$#.") != sym]
        return sym, (others[0] if others else name)
    # رمز بأحرف مختلطة مثل StETH بجانب اسم من عدة كلمات
    if len(single) == 1 and len(lines) >= 2 and single[0].upper() not in STOP:
        other = [l for l in lines[:2] if l.strip("$#.") != single[0]]
        if other and " " in other[0].strip():
            return single[0].upper(), other[0]
    # "Rollbit Coin  RLB" في سطر واحد
    if len(lines) > 1 and not single:
        return None, None
    m = re.search(r"\s([A-Z][A-Z0-9]{1,11})\s*$", lines[0])
    if m and m.group(1) not in STOP:
        return m.group(1), lines[0][:m.start()].strip()
    if single and single[0].upper() in NAMES:
        return NAMES[single[0].upper()], name
    return None, None


def symbol_from_label(text):
    """صيغة: 🔻اسم التوكن : HTX (HTX DAO)"""
    m = re.search(r"اسم\s*(?:العملة|العمله|التوكن|المشروع)\s*[:：]?\s*([^\n]*)\n?([^\n]*)", text)
    if not m:
        return None, None
    region = m.group(1).strip() or m.group(2).strip()
    region = re.sub(r"^[\s🔻▫️▪️•\-–:]+", "", region)
    p = re.search(r"\(([A-Za-z0-9]{1,14})\)", region)
    for w in re.findall(r"\$?[A-Za-z0-9]+", region):
        w2 = w.lstrip("$")
        if w2.upper() in NAMES: return NAMES[w2.upper()], region
        if w.startswith("$"): return w2.upper(), region
    if p and p.group(1).upper() == p.group(1): return p.group(1), region
    caps = [w for w in re.findall(r"[A-Z][A-Z0-9]{1,11}", region) if w not in STOP]
    if caps: return caps[0], region
    return None, None


def extract(pid, text, img):
    if not text or len(text) > 1500:
        return None
    if "بوت" in text or "Bot" in text or "اشتراك" in text:
        return None
    sym, name = symbol_from_label(text)
    if not sym and len(text) < 600:
        sym, name = symbol_from_lines(text)
    if not sym:
        return None
    s = verdict_from_text(text) or verdict_from_image(img)
    if not s:
        return None
    note = f"{name} — {LABELS[s]}"
    extra = [l.strip() for l in text.split("\n") if re.search(r"[؀-ۿ]{3}", l)
             and "الحكم" not in l and not l.strip().startswith("#") and "اسم" not in l
             and not re.search(r"رابط|http|▫️|عنوان", l)]
    if extra and len(extra[0]) > 10:
        note += " — " + extra[0][:140]
    return sym.upper(), {"s": s, "n": note[:250], "u": f"https://t.me/{CHANNEL}/{pid}", "id": pid}


# ---------------------------------------------------------------- التشغيل
def main():
    old = {}
    if os.path.exists(OUT) and not FULL:
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    coins = old.get("coins", {})
    last = int(old.get("last_post", 0))

    found, newest, before, pages = {}, last, None, 0
    while pages < MAX_PAGES:
        page = get(f"https://t.me/s/{CHANNEL}" + (f"?before={before}" if before else ""))
        if not page:
            break
        posts = parse_page(page)
        pages += 1
        if not posts:
            break
        ids = [p[0] for p in posts]
        newest = max(newest, max(ids))
        for pid, text, img in posts:
            if pid <= last:
                continue
            r = extract(pid, text, img)
            if r:
                sym, e = r
                if sym not in found or found[sym]["id"] < pid:
                    found[sym] = e
        lo = min(ids)
        if lo <= last + 1 or lo <= 1 or (before and lo >= before):
            break
        before = lo
        time.sleep(0.5)

    for sym, e in found.items():
        if sym not in coins or coins[sym].get("id", 0) <= e["id"]:
            coins[sym] = e

    stats = {k: sum(1 for c in coins.values() if c["s"] == k) for k in LABELS}
    out = {
        "source": f"https://t.me/{CHANNEL}",
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "last_post": newest,
        "count": len(coins),
        "stats": stats,
        "coins": dict(sorted(coins.items())),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"pages={pages} new={len(found)} total={len(coins)} {stats} last_post={newest}")


if __name__ == "__main__":
    main()
