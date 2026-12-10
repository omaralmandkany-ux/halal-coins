(async function () {
  const { settings, db, remoteDB } = await HALAL.loadAll();
  const $ = (id) => document.getElementById(id);

  $("enabled").checked = settings.enabled;
  $("enabled").onchange = () => {
    settings.enabled = $("enabled").checked;
    chrome.storage.local.set({ settings });
  };

  const counts = { halal: 0, doubt: 0, haram: 0 };
  for (const k in db) if (counts[db[k].s] !== undefined) counts[db[k].s]++;
  for (const s in counts) $("c-" + s).textContent = "(" + counts[s] + ")";
  if (remoteDB && remoteDB.updated) $("upd").textContent = "آخر تحديث للأحكام: " + remoteDB.updated;

  $("q").oninput = () => {
    const v = $("q").value.trim().toUpperCase().replace(/[\/\-].*$/, "").replace(/^\$/, "");
    const r = $("result");
    r.className = "result";
    r.textContent = "";
    if (!v) return;
    const e = db[v];
    if (!e) { r.textContent = v + ": لا يوجد حكم لها في القناة"; r.classList.add("unknown"); return; }
    r.classList.add(e.s);
    const b = document.createElement("b");
    b.textContent = v + " — " + HALAL.LABELS[e.s];
    r.appendChild(b);
    const d = document.createElement("div");
    d.textContent = e.n || "";
    r.appendChild(d);
    const s = document.createElement("small");
    s.style.color = "#6b7280";
    s.textContent = "المصدر: " + (HALAL.SOURCES[e.src] || "");
    r.appendChild(s);
    if (e.u) {
      const a = document.createElement("a");
      a.href = e.u; a.target = "_blank"; a.textContent = " — المنشور";
      r.appendChild(a);
    }
  };

  $("open").onclick = () => chrome.runtime.openOptionsPage();
})();
