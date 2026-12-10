const $ = (id) => document.getElementById(id);
let state;
const LIMIT = 400;

function save(obj) { return new Promise((r) => chrome.storage.local.set(obj, r)); }
function msg(el, text, bad) { el.textContent = text; el.className = bad ? "err" : "ok"; }

async function refresh() {
  state = await HALAL.loadAll();
  const s = state.settings;
  $("enabled").checked = s.enabled;
  $("showUnknown").checked = s.showUnknown;
  $("style").value = s.style;
  $("position").value = s.position;
  const r = state.remoteDB;
  $("syncInfo").textContent = r && r.updated ? "آخر تحديث للأحكام: " + r.updated : "لم تُحمَّل الأحكام بعد";
  const hidden = Object.keys(state.overrides).filter((k) => state.overrides[k].s === "remove");
  $("hiddenList").textContent = hidden.length ? "العملات المخفية: " + hidden.join("، ") : "";
  render();
}

function render() {
  const f = $("filter").value.trim().toUpperCase();
  const fs = $("fs").value;
  const tb = $("tbody");
  tb.innerHTML = "";
  const keys = Object.keys(state.db).sort();
  $("count").textContent = "(" + keys.length + ")";
  let shown = 0, matched = 0;
  for (const k of keys) {
    const e = state.db[k];
    if (f && !k.includes(f) && !(e.n || "").toUpperCase().includes(f)) continue;
    if (fs && e.s !== fs) continue;
    matched++;
    if (shown >= LIMIT) continue;
    shown++;
    const tr = document.createElement("tr");
    tr.className = e.s;
    const td1 = document.createElement("td"); td1.className = "sym"; td1.textContent = k;
    const td2 = document.createElement("td"); td2.textContent = HALAL.LABELS[e.s];
    const td3 = document.createElement("td"); td3.textContent = e.n || "";
    const td4 = document.createElement("td");
    if (e.u) {
      const a = document.createElement("a");
      a.href = e.u; a.target = "_blank"; a.textContent = e.u.split("/").pop();
      td4.appendChild(a);
    }
    tr.append(td1, td2, td3, td4);
    tb.appendChild(tr);
  }
  $("more").textContent = matched > shown ? "يظهر أول " + shown + " من " + matched + "، استخدم البحث للوصول لعملة معينة." : "";
}

["enabled", "showUnknown", "style", "position"].forEach((id) => $(id).onchange = () => save({
  settings: {
    enabled: $("enabled").checked,
    showUnknown: $("showUnknown").checked,
    style: $("style").value,
    position: $("position").value
  }
}));
$("filter").oninput = render;
$("fs").onchange = render;

$("sync").onclick = async () => {
  msg($("syncMsg"), "جارٍ التحديث…", false);
  const r = await HALAL.syncRemote();
  if (r.ok) msg($("syncMsg"), "تم تحميل " + r.n + " حكماً ✓", false);
  else msg($("syncMsg"), "تعذّر التحديث: " + r.msg, true);
  refresh();
};

$("hide").onclick = async () => {
  const sym = $("hideSym").value.trim().toUpperCase().replace(/^\$/, "");
  if (!/^[A-Z0-9]{1,15}$/.test(sym)) { msg($("ioMsg"), "رمز غير صحيح", true); return; }
  const ov = Object.assign({}, state.overrides, { [sym]: { s: "remove" } });
  await save({ overrides: ov });
  $("hideSym").value = "";
  refresh();
};

$("reset").onclick = async () => {
  await save({ overrides: {} });
  msg($("ioMsg"), "تم ✓", false);
  refresh();
};

refresh();
