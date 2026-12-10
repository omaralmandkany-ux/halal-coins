// كل الأحكام مأخوذة من قناة كريبتو إسلام فقط: https://t.me/CrypoIslam
// تُقرأ القناة تلقائياً وتُحفظ في ملف عام على GitHub، والإضافة تجلبه كل 6 ساعات.
(function (g) {
  const REMOTE_URL = "https://raw.githubusercontent.com/omaralmandkany-ux/halal-coins/main/coins.json";
  const CHANNEL_URL = "https://t.me/CrypoIslam";

  const DEFAULT_SETTINGS = { enabled: true, showUnknown: false, style: "dot", position: "after" };

  const LABELS = { halal: "مباح", haram: "غير مباح", doubt: "فيه شبهة", unknown: "لا يوجد حكم من القناة" };
  const SOURCES = { remote: "قناة كريبتو إسلام", user: "تعديلك اليدوي" };

  // يدمج: أحكام القناة ← تعديلاتك اليدوية (إن وجدت)
  function loadAll() {
    return new Promise((resolve) => {
      chrome.storage.local.get(["settings", "overrides", "remoteDB"], (r) => {
        const settings = Object.assign({}, DEFAULT_SETTINGS, r.settings || {});
        const db = {};
        if (r.remoteDB && r.remoteDB.coins) {
          for (const k in r.remoteDB.coins) db[k] = Object.assign({}, r.remoteDB.coins[k], { src: "remote" });
        }
        const ov = r.overrides || {};
        for (const k in ov) {
          if (ov[k] && ov[k].s === "remove") delete db[k];
          else if (ov[k]) db[k] = Object.assign({}, ov[k], { src: "user" });
        }
        resolve({ settings, db, overrides: ov, remoteDB: r.remoteDB || null });
      });
    });
  }

  function cleanCoins(obj) {
    const src = obj && obj.coins ? obj.coins : obj;
    const out = {};
    if (!src || typeof src !== "object") return out;
    for (const k in src) {
      const sym = String(k).toUpperCase().trim();
      let v = src[k];
      if (typeof v === "string") v = { s: v };
      if (!v || !["halal", "haram", "doubt"].includes(v.s)) continue;
      if (!/^[A-Z0-9]{1,15}$/.test(sym)) continue;
      const e = { s: v.s, n: typeof v.n === "string" ? v.n.slice(0, 300) : "" };
      if (typeof v.u === "string" && /^https:\/\/t\.me\//.test(v.u)) e.u = v.u;
      out[sym] = e;
    }
    return out;
  }

  function saveData(j, url) {
    const coins = cleanCoins(j);
    const n = Object.keys(coins).length;
    if (!n) return Promise.resolve({ ok: false, msg: "الملف لا يحتوي أحكاماً" });
    return new Promise((resolve) =>
      chrome.storage.local.set({ remoteDB: { coins, url, at: Date.now(), updated: j.updated || "" } }, () =>
        resolve({ ok: true, n, updated: j.updated || "" })));
  }

  // جلب آخر الأحكام
  async function syncRemote() {
    try {
      const res = await fetch(REMOTE_URL + "?t=" + Date.now(), { cache: "no-store" });
      if (!res.ok) throw new Error("HTTP " + res.status);
      return await saveData(await res.json(), REMOTE_URL);
    } catch (e) {
      return { ok: false, msg: e.message };
    }
  }

  // نسخة الأحكام المرفقة داخل الإضافة (تُستخدم أول مرة فقط إن لم يتوفر إنترنت)
  async function loadBundled() {
    try {
      const res = await fetch(chrome.runtime.getURL("data/coins.json"));
      return await saveData(await res.json(), "bundled");
    } catch (e) {
      return { ok: false, msg: e.message };
    }
  }

  g.HALAL = { REMOTE_URL, CHANNEL_URL, DEFAULT_SETTINGS, LABELS, SOURCES, loadAll, cleanCoins, syncRemote, loadBundled };
})(typeof self !== "undefined" ? self : this);
