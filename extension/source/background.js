importScripts("db.js");

async function firstLoad() {
  const r = await new Promise((res) => chrome.storage.local.get(["remoteDB"], res));
  if (!r.remoteDB) await HALAL.loadBundled();
  await HALAL.syncRemote();
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create("sync", { periodInMinutes: 360 });
  firstLoad();
});
chrome.runtime.onStartup.addListener(() => HALAL.syncRemote());
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "sync") HALAL.syncRemote(); });
chrome.runtime.onMessage.addListener((msg, _s, reply) => {
  if (msg === "sync") { HALAL.syncRemote().then(reply); return true; }
});
