// يبحث في الصفحة عن رموز العملات ويضع بجانبها علامة ملونة
(function () {
  const QUOTES = ["FDUSD", "USDT", "USDC", "BUSD", "TUSD", "DAI", "USD", "BTC", "ETH", "BNB", "EUR", "TRY", "BRL", "OKB"];
  const SKIP = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEXTAREA", "INPUT", "SELECT", "OPTION", "CODE", "PRE", "SVG", "CANVAS"]);
  let DB = {}, S = HALAL.DEFAULT_SETTINGS;

  function normalize(b) {
    const m = b.match(/^(1000000|100000|10000|1000|1M|1K|K)([A-Z][A-Z0-9]{1,})$/);
    if (m && !DB[b] && DB[m[2]]) return m[2];
    return b;
  }

  // يحوّل نصاً مثل "BTC" أو "BTC/USDT" أو "BTCUSDT" أو "BTC-USDT-SWAP" إلى رمز العملة
  function parse(text) {
    let t = text.replace(/\s+/g, "");
    if (t.length < 2 || t.length > 26) return null;
    t = t.replace(/[-_]?(SWAP|PERP|PERPETUAL)$/i, "").replace(/(永续|Perp)$/, "");
    if (!/^[A-Z0-9]+([\/\-_][A-Z0-9]+)?$/.test(t)) return null;
    let base = t, isPair = false;
    const m = t.match(/^([A-Z0-9]+)[\/\-_]([A-Z0-9]+)$/);
    if (m) { base = m[1]; isPair = true; }
    else if (!DB[normalize(base)]) {
      for (const q of QUOTES) {
        if (base.length >= q.length + 2 && base.endsWith(q)) { base = base.slice(0, -q.length); isPair = true; break; }
      }
    }
    base = normalize(base);
    if (!/[A-Z]/.test(base) || base.length < 2) return null;
    return { base, isPair };
  }

  function clear(el) {
    if (el.hasAttribute("data-hx")) {
      el.removeAttribute("data-hx");
      el.removeAttribute("data-hx-sym");
      el.removeAttribute("data-hx-label");
    }
  }

  function markedAncestor(el, sym) {
    let p = el.parentElement;
    for (let i = 0; p && i < 3; i++, p = p.parentElement) {
      if (p.getAttribute && p.getAttribute("data-hx-sym") === sym) return true;
    }
    return false;
  }

  function evalEl(el) {
    if (!el || el.nodeType !== 1 || SKIP.has(el.tagName) || el.isContentEditable) return;
    if (el.id === "hx-tip") return;
    if (!S.enabled) { clear(el); return; }
    const txt = el.textContent || "";
    if (txt.length > 30 || el.childElementCount > 3) { clear(el); return; }
    const p = parse(txt);
    if (!p) { clear(el); return; }
    const entry = DB[p.base];
    let status;
    if (entry) status = entry.s;
    else if (S.showUnknown && p.isPair) status = "unknown";
    else { clear(el); return; }
    if (markedAncestor(el, p.base)) { clear(el); return; }
    el.querySelectorAll("[data-hx]").forEach(clear);
    if (el.getAttribute("data-hx") !== status || el.getAttribute("data-hx-sym") !== p.base) {
      el.setAttribute("data-hx", status);
      el.setAttribute("data-hx-sym", p.base);
      el.setAttribute("data-hx-label", status === "unknown" ? "؟" : (HALAL.LABELS[status] || ""));
    }
  }

  // ---------- الفحص ----------
  const queue = new Set();
  let timer = null;
  function enqueue(el) { if (el) queue.add(el); if (!timer) timer = setTimeout(flush, 250); }
  function flush() {
    timer = null;
    const items = Array.from(queue); queue.clear();
    for (const el of items) if (el.isConnected) evalEl(el);
  }
  function scanTree(root) {
    if (!root) return;
    if (root.nodeType === 3) { enqueue(root.parentElement); return; }
    if (root.nodeType !== 1 || SKIP.has(root.tagName)) return;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: (n) => (n.nodeValue && n.nodeValue.trim().length >= 2 && n.nodeValue.length <= 30) ? 1 : 3
    });
    let n;
    while ((n = w.nextNode())) {
      enqueue(n.parentElement);
      // أيضاً العنصر الأب (لحالة "BTC" + "/USDT" في عنصرين)
      if (n.parentElement && n.parentElement.parentElement) enqueue(n.parentElement.parentElement);
    }
  }
  function fullRescan() {
    document.querySelectorAll("[data-hx]").forEach((el) => enqueue(el));
    scanTree(document.body);
  }

  new MutationObserver((muts) => {
    for (const m of muts) {
      if (m.type === "characterData") {
        const pe = m.target.parentElement;
        enqueue(pe); if (pe) enqueue(pe.parentElement);
      } else {
        m.addedNodes.forEach(scanTree);
        if (m.target.nodeType === 1 && m.target.hasAttribute("data-hx")) enqueue(m.target);
      }
    }
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });

  // ---------- نافذة التوضيح عند المرور ----------
  const tip = document.createElement("div");
  tip.id = "hx-tip";
  tip.dir = "rtl";
  document.documentElement.appendChild(tip);
  document.addEventListener("mouseover", (e) => {
    const el = e.target.closest && e.target.closest("[data-hx]");
    if (!el) { tip.style.display = "none"; return; }
    const sym = el.getAttribute("data-hx-sym");
    const st = el.getAttribute("data-hx");
    const entry = DB[sym];
    tip.className = "hx-" + st;
    tip.innerHTML = "";
    const h = document.createElement("b");
    h.textContent = sym + " — " + (HALAL.LABELS[st] || "");
    tip.appendChild(h);
    const p = document.createElement("div");
    p.textContent = entry && entry.n ? entry.n : "لا يوجد حكم لهذه العملة في قناة كريبتو إسلام";
    tip.appendChild(p);
    if (entry && entry.src) {
      const s = document.createElement("small");
      s.textContent = "المصدر: " + (HALAL.SOURCES[entry.src] || "") + (entry.u ? " (منشور " + entry.u.split("/").pop() + ")" : "");
      tip.appendChild(s);
    }
    const r = el.getBoundingClientRect();
    tip.style.display = "block";
    tip.style.top = Math.min(window.innerHeight - 90, r.bottom + 6) + "px";
    tip.style.left = Math.max(6, Math.min(window.innerWidth - 290, r.left)) + "px";
  }, true);
  window.addEventListener("scroll", () => { tip.style.display = "none"; }, true);

  // ---------- التحميل ----------
  function applySettings() {
    document.documentElement.setAttribute("data-hx-style", S.style);
    document.documentElement.setAttribute("data-hx-pos", S.position);
  }
  async function reload() {
    const all = await HALAL.loadAll();
    DB = all.db; S = all.settings;
    applySettings();
    fullRescan();
  }
  chrome.storage.onChanged.addListener(reload);
  reload();
  setTimeout(fullRescan, 3000);
})();
