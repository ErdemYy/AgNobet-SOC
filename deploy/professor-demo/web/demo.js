"use strict";
const app = document.querySelector("#app");
const notice = document.querySelector("#notice");
const params = new URLSearchParams(location.hash.slice(1));
let ticket = params.get("access");
if (ticket) history.replaceState(null, "", "/");
let state;
let language = "tr";
let closed = false;
const t = (tr, en) => language === "tr" ? tr : en;
const local = value => t(value[0], value[1]);
const esc = value => String(value).replace(/[&<>"']/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);
const brand = ' <span class="brand"><img src="/icon.svg" alt="">AğNöbet</span>';
const demo = () => t("Demo Verisi", "Demo Data");
const demoBadge = () => `<span class="demo-badge">${demo()}</span>`;
const time = stamp => `<time datetime="${esc(stamp)}">${esc(stamp.replace("T", " ").replace("Z", " UTC"))}</time>`;
const routeLink = (where, name, css = "", label = "") => `<a class="${css}" href="#${esc(where)}"${label ? ` aria-label="${esc(label)}"` : ""}>${esc(name)}</a>`;
const severity = level => level === "medium" ? t("Orta", "Medium") : t("Düşük", "Low");
const pill = level => `<span class="pill ${level === "medium" ? "medium" : ""}">${severity(level)}</span>`;

function message(text) {
  notice.textContent = text;
}

async function request(path, body) {
  const options = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const response = await fetch(path, { cache: "no-store", ...options });
  if (!response.ok) {
    const error = new Error("demo_api");
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function heading(title, desc) {
  return `<header class="soc-page-heading"><h1 tabindex="-1">${esc(title)}</h1>
    <p class="muted">${esc(desc)}</p></header>`;
}

function panel(title, content) {
  return `<section class="card-surface soc-panel"><h2>${esc(title)}</h2>${content}</section>`;
}

function fields(items) {
  return `<dl>${items.map(([label, value]) =>
    `<div class="spec"><dt>${esc(label)}</dt><dd>${value}</dd></div>`).join("")}</dl>`;
}

function table(columns, rows) {
  if (!rows.length) return `<p class="empty" role="status">${t("Filtreye uyan demo kaydı bulunamadı.", "No demo records match the filter.")}</p>`;
  return `<div class="table-wrap"><table><thead><tr>${columns.map(c => `<th scope="col">${esc(c)}</th>`).join("")}</tr></thead>
  <tbody>${rows.map(row => `<tr>${row.map(cell => `<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

function filters(choices, label) {
  return `<div class="filters">
    <div><label for="search">${t("Ara", "Search")}</label><input type="search" id="search" maxlength="70" autocomplete="off"></div>
    <div><label for="filter">${label}</label><select id="filter"><option value="">${t("Tümü", "All")}</option>
    ${choices.map(([id, title]) => `<option value="${esc(id)}">${esc(title)}</option>`).join("")}</select></div>
    <button type="button" data-clear>${t("Temizle", "Clear")}</button>
  </div><div id="rows"></div>`;
}

function setupFilters(values, columns, row, category, query) {
  const input = document.querySelector("#search");
  const select = document.querySelector("#filter");
  const output = document.querySelector("#rows");
  const lower = value => String(value).toLocaleLowerCase(language);
  const render = () => {
    const term = lower(input.value.trim());
    const selected = values.filter(entry => (!select.value || category(entry) === select.value)
      && (!term || lower(query(entry)).includes(term)));
    output.innerHTML = table(columns, selected.map(row));
  };
  input.addEventListener("input", render);
  select.addEventListener("change", render);
  document.querySelector("[data-clear]").onclick = () => {
    select.value = "";
    input.value = "";
    render();
    input.focus();
  };
  render();
}

const pages = () => [
  ["overview", t("SOC Genel Bakış", "SOC Overview")], ["sensors", t("Sensörler", "Sensors")],
  ["analysis", t("Analiz · Telemetri", "Analysis · Telemetry")], ["detections", t("Tespitler", "Detections")],
  ["incidents", t("Vakalar", "Incidents")], ["timeline", t("Zaman Çizelgesi", "Timeline")],
  ["orbital", t("Yörünge", "Orbital")], ["settings", t("Ayarlar", "Settings")],
  ["status", t("Sistem Durumu", "System Status")],
];

function welcome(login) {
  return `<div class="welcome"><header>${brand}${demoBadge()}</header><main id="content" tabindex="-1">
    ${login ? `<section class="card-surface login-card">
      <h1 tabindex="-1">${t("Yerel demo girişi", "Local demo sign-in")}</h1>
      <p>${t("Bu Windows oturumunda başlatıcının oluşturduğu tek kullanımlık anahtarla giriş yapın.", "Sign in with the one-time key created by the launcher in this Windows session.")}</p>
      <div class="actions"><button class="primary" type="button" data-login>${t("Demo oturumunu aç", "Start demo session")}</button></div>
      <p class="muted">${t("Ürün hesabı, PostgreSQL veya Redis kimlik bilgisi gerekmez.", "This mode requires no product account or PostgreSQL or Redis credentials.")}</p>
    </section>` : `<div class="intro"><h1 tabindex="-1">${t("Ağ görünürlüğü ve olay inceleme", "Network visibility and incident review")}</h1>
      <p>${t("Sensör gözleminden vaka kanıtına kadar AğNöbet'in yerel gösterimi. Sabit tarihli, sentetik kayıtlar kullanılır. Canlı telemetri ve motorlar kapalıdır.", "Explore AğNöbet from sensor observation to incident evidence. Records are synthetic and have fixed timestamps. Live telemetry and engines are off.")}</p>
      <div class="actions">${routeLink("login", t("Demo girişine git", "Go to demo sign-in"), "button primary")}</div>
    </div>`}
  </main></div>`;
}

function shell(page, content) {
  return `<div class="soc-app">
    <aside class="soc-sidebar demo-sidebar">
      <div class="soc-brand">${brand}</div>
      <div class="soc-workspace-label"><span class="soc-workspace-dot"></span>${t("Yerel SOC", "Local SOC")}<span class="soc-workspace-tag">DEMO</span></div>
      <nav aria-label="${t("SOC gezinme", "SOC navigation")}">
      ${pages().map(([slug, name]) => `<a class="soc-nav-link" href="#${slug}" ${page === slug ? 'aria-current="page"' : ''}>
       ${esc(name)}<span class="soc-nav-active"></span></a>`).join("")}</nav>
      <div class="soc-sidebar-foot"><p class="soc-source-label">${t("SENTETİK • SALT OKUNUR", "SYNTHETIC • READ ONLY")}</p></div>
    </aside>
    <header class="soc-topbar demo-topbar"><div class="soc-breadcrumb"><strong>AğNöbet</strong><span>/</span><span class="mode">DEMO_LOW_MEMORY</span></div>
      <div class="soc-topbar-tools">
        <button type="button" data-language aria-label="${t("Change language to English", "Dili Türkçeye değiştir")}">${t("EN", "TR")}</button>
        <button type="button" data-stop>${t("Güvenli kapat", "Shut down safely")}</button>
      </div>
    </header>
    <main class="soc-content demo-main" id="content" tabindex="-1">
      <div class="demo-banner">${demoBadge()}<span>${t("Sabit tarihli sentetik veri · Canlı motor ve sensör bağlantısı kapalı", "Fixed-date synthetic data · Live engines and sensors are off")}</span></div>
      <div class="soc-page">${content}</div>
    </main>
  </div>`;
}

function overview() {
  const d = state.data;
  const values = [
    [t("Sensör", "Sensors"), d.sensors.length, "sensors"],
    [t("Gözlem", "Observations"), d.observations.length, "analysis"],
    [t("Tespit", "Detections"), d.detections.length, "detections"],
    [t("Vaka", "Incidents"), d.incidents.length, "incidents"],
  ];
  return heading(t("SOC Genel Bakış", "SOC Overview"), t("Sabit demo veri kümesiyle kayıtların izini sürün.", "Trace records in the fixed demo dataset.")) +
    `<div class="soc-metric-grid section">${values.map(([label,count,where]) => `<div class="soc-metric card-surface">
      <p class="soc-metric-label">${label}</p><p class="soc-metric-value">${count}</p>${routeLink(where,t("İncele","Explore"),"",label+" · "+t("İncele","Explore"))}</div>`).join("")}</div>
    <div class="cards section">${panel(t("İnceleme kuyruğu", "Review queue"), d.incidents.map(c =>
      `<p>${routeLink("incidents/"+c.id,local(c.title))} · ${pill(c.severity)}</p>`).join(""))}
    ${panel(t("Çalışma durumu","Operating state"), `<p class="offline">${t("Canlı sensör 0 • Ağ analizi kapalı","0 live sensors • Network analysis off")}</p>
      <p>${t("Örnek küme başlangıcı", "Example dataset start")} ${time(d.stamp)}</p>`)}</div>`;
}

const lookup = (group,id) => state.data[group].find(item => item.id === id);
function sensors() {
  return heading(t("Sensörler","Sensors"),t("Kayıtlar örnek sensör kimliğini gösterir.", "Records describe example sensor identities.")) +
    `<div class="section">${table([t("Kimlik","ID"),t("Sensör","Sensor"),t("Durum","Status"),t("Gözlem","Observations")],
      state.data.sensors.map(s => [esc(s.id),esc(s.name),`<span class="offline">${t("Çevrim dışı","Offline")}</span>`,
        state.data.observations.filter(o=>o.sensor===s.id).length]))}</div>`;
}

function analysis() {
  const runs=state.data.runs;
  return heading(t("Analiz ve Telemetri","Analysis and Telemetry"),t("Hazır sentetik kayıtları inceleyin. PCAP yükleme ve motor çalıştırma bu profilde kapalıdır.", "Inspect prepared synthetic records. PCAP upload and engine execution are disabled in this profile.")) +
    `<div class="cards section">${runs.map(r=>panel(r.capture,`<p>${esc(r.id)} · ${esc(local(r.purpose))}</p><p>${time(r.time)}</p>`)).join("")}</div>
    <section class="section"><h2>${t("Gözlemler", "Observations")}</h2>${filters(runs.map(r=>[r.id,r.id]),t("Analiz","Analysis"))}</section>`;
}

function detections(id) {
  const sig=lookup("detections",id);
  if (!id) return heading(t("Tespitler","Detections"),t("Sentetik gözlemlere bağlanan örnek sinyalleri inceleyin.", "Inspect example signals linked to synthetic observations.")) +
    `<div class="section">${filters(["medium","low"].map(v=>[v,severity(v)]),t("Önem","Severity"))}</div>`;
  if (!sig) return missing();
  return heading(local(sig.title),local(sig.reason)) + `<section class="section">${panel(sig.id,
    fields([[t("Önem","Severity"),pill(sig.severity)],[t("Zaman","Time"),time(sig.time)],
      [t("Kanıt","Evidence"),sig.observations.map(o=>routeLink("evidence/"+o,o)).join(" · ")]]))}
    <div class="actions">${routeLink("detections",t("Tespit listesine dön","Back to detections"),"button")}</div></section>`;
}

function incident(id) {
  const c=lookup("incidents",id);
  if (!id) return heading(t("Vakalar","Incidents"),t("Birleştirilen demo tespitleri vaka görünümünde.", "Combined demo detections appear in the incident view.")) +
    `<div class="section">${filters(["medium","low"].map(v=>[v,severity(v)]),t("Önem","Severity"))}</div>`;
  if (!c) return missing();
  const signals = c.detections.map(d=>lookup("detections",d));
  const marked=state.preferences.bookmarks.includes(id);
  return heading(local(c.title),local(c.reason)) + `<section class="section">
    ${panel(c.id, fields([[t("Önem","Severity"),pill(c.severity)],[t("Durum","Status"),t("İnceleme","In review")],
      [t("Olay zamanı","Event time"),time(c.time)],[t("Tespitler","Detections"),signals.map(d=>routeLink("detections/"+d.id,d.id)).join(" · ")],
      [t("Kanıt","Evidence"),signals.flatMap(d=>d.observations).map(o=>routeLink("evidence/"+o,o)).join(" · ")]]))}
    <div class="actions"><button type="button" data-mark="${esc(id)}" aria-pressed="${marked}">${marked ? t("İşareti kaldır","Remove bookmark") : t("Bu vakayı işaretle","Bookmark this incident")}</button>
    ${routeLink("timeline/"+id,t("Zaman çizelgesi","Timeline"),"button")}
    ${routeLink("orbital/"+id,t("Yörüngeye aç","Open in Orbital"),"button")}</div></section>`;
}

function evidence(id) {
  const row=lookup("observations",id);
  if (!row) return missing();
  const signals=state.data.detections.filter(d=>d.observations.includes(id));
  const run=lookup("runs",row.run);
  const sensor=lookup("sensors",row.sensor);
  return heading(t("Kanıt Kaydı","Evidence Record"),local(row.summary)) + `<section class="section">
    ${panel(row.id,fields([[t("Kaynak","Source"),t("Sentetik demo gözlemi","Synthetic demo observation")],
      [t("Analiz","Analysis"),esc(run.id+" · "+run.capture)],[t("Sensör","Sensor"),esc(sensor.name)],
      [t("Zaman","Time"),time(row.time)],[t("Protokol","Protocol"),esc(row.kind)],
      [t("Adresler","Addresses"),`<span class="mono">${esc(row.src)} → ${esc(row.dst)}</span>`],
      [t("Tespit bağlantısı","Detection link"),signals.map(d=>routeLink("detections/"+d.id,d.id)).join(" · ")]]))}
    <div class="actions">${routeLink("analysis",t("Gözlem listesi","Observation list"),"button")}</div></section>`;
}

function caseLineage(id) {
  const c=lookup("incidents",id)||state.data.incidents[0];
  const detections=c.detections.map(d=>lookup("detections",d));
  const observations=[...new Set(detections.flatMap(d=>d.observations))].map(o=>lookup("observations",o));
  return {c,detections,observations};
}

function timeline(id) {
  const {c,detections,observations}=caseLineage(id);
  const events=[
    ...observations.map(o=>[o.time,"evidence/"+o.id,o.id+" · "+local(o.summary)]),
    ...detections.map(d=>[d.time,"detections/"+d.id,d.id+" · "+local(d.title)]),
    [c.time,"incidents/"+c.id,c.id+" · "+local(c.title)],
  ].sort((a,b)=>a[0].localeCompare(b[0]));
  return heading(t("Zaman Çizelgesi","Timeline"),local(c.title)) + `<section class="section">
    ${panel(t("UTC sıralı olaylar","Events sorted in UTC"),`<ol class="timeline">${events.map(([at,where,label])=>
      `<li class="soc-activity-item">${time(at)}${routeLink(where,label)}</li>`).join("")}</ol>`)}</section>`;
}

function orbital(id) {
  const {c}=caseLineage(id);
  return heading(t("Yörünge","Orbital"),t("Vaka, tespit ve kanıt arasındaki bağlantıyı inceleyin. Düğüm düğmeleri klavye ile kullanılabilir.", "Explore the links between incident, detection and evidence. Node buttons support keyboard navigation.")) +
    `<div class="orbital-grid section"><section class="card-surface soc-panel"><h2>${esc(local(c.title))}</h2>
    <div class="orbit-board" id="orbit"></div><div class="orbit-nodes" id="nodes"></div></section>
    <section class="card-surface soc-panel" aria-live="polite" id="node-details"></section></div>`;
}

function setOrbit(id) {
  const {c,detections,observations}=caseLineage(id);
  const nodes=[
    {row:c,route:"incidents",label:local(c.title),x:95,y:128},
    ...detections.map((d,i)=>({row:d,route:"detections",label:local(d.title),x:310,y:75+i*105})),
    ...observations.map((o,i)=>({row:o,route:"evidence",label:local(o.summary),x:528,y:51+i*78})),
  ];
  const edges=detections.flatMap(d=>[[c.id,d.id],...d.observations.map(o=>[d.id,o])]);
  const board=document.querySelector("#orbit");
  const btns=document.querySelector("#nodes");
  const details=document.querySelector("#node-details");
  btns.innerHTML=nodes.map(n=>`<button type="button" data-node="${n.row.id}">${n.row.id}</button>`).join("");
  function draw(active) {
    const pos=key=>nodes.find(n=>n.row.id===key);
    board.innerHTML=`<svg viewBox="0 0 620 260" aria-hidden="true">
      ${edges.map(([from,to])=>`<line x1="${pos(from).x}" y1="${pos(from).y}" x2="${pos(to).x}" y2="${pos(to).y}"></line>`).join("")}
      ${nodes.map(n=>`<g class="${n===active?"is-selected":""}"><circle cx="${n.x}" cy="${n.y}" r="31"></circle>
        <text x="${n.x}" y="${n.y+4}">${esc(n.row.id)}</text></g>`).join("")}</svg>`;
    for (const button of btns.querySelectorAll("button")) button.setAttribute("aria-pressed",String(button.dataset.node===active.row.id));
    const connected=edges.filter(e=>e.includes(active.row.id)).map(pair=>pair.find(v=>v!==active.row.id));
    details.innerHTML=`<h2>${esc(active.row.id)}</h2><p>${esc(active.label)}</p>
      <p>${time(active.row.time)}</p><p>${t("Bağlantılar", "Connections")} · ${connected.map(esc).join(", ")}</p>
      <p>${routeLink(active.route+"/"+active.row.id,t("Kaydı aç","Open record"))}</p>`;
  }
  btns.addEventListener("click",event=>{
    const button=event.target.closest("[data-node]");
    if (button) draw(nodes.find(n=>n.row.id===button.dataset.node));
  });
  draw(nodes[0]);
}

function settings() {
  const marks=state.preferences.bookmarks;
  return heading(t("Ayarlar","Settings"),t("Dil ve vaka işaretleri yalnız bu Windows profilinde saklanır.", "Language and incident bookmarks are stored only in this Windows profile.")) +
    `<div class="cards section">${panel(t("Görünüm","Display"),`<p>${t("Arayüz dili","Interface language")} · ${t("Türkçe","English")}</p>
      <div class="actions"><button type="button" data-language>${t("English","Türkçe")}</button></div>`)}
    ${panel(t("İşaretli vakalar","Bookmarked incidents"),marks.length?marks.map(id=>`<p>${routeLink("incidents/"+id,local(lookup("incidents",id).title))}</p>`).join(""):
      `<p class="muted">${t("Henüz işaretli vaka yok.","No bookmarked incidents yet.")}</p>`)}</div>`;
}

function status() {
  const r=state.resources;
  return heading(t("Sistem Durumu","System Status"),t("Kaynak değerleri son yerel ölçümdür. Diğer projelere bağlantı kurulmaz.", "Resource values reflect the latest local sample. The demo does not connect to other projects.")) +
    `<div class="cards section">${panel(t("Demo çalışma profili","Demo operating profile"),fields([
      [t("Profil","Profile"),"DEMO_LOW_MEMORY"],[t("Guest bellek bütçesi","Guest memory budget"),"0 MiB"],
      [t("Windows boş RAM","Windows available RAM"),r.available_mib+" MiB"],[t("Commit payı","Commit headroom"),r.commit_mib+" MiB"],
      [t("Disk boşluğu","Free disk"),r.disk_mib+" MiB"],[t("Demo sunucusu bellek sınırı","Demo server memory limit"),r.server_limit_mib+" MiB"],
    ]))}${panel(t("Servisler ve veri","Services and data"),fields([
      [t("Canlı sensörler","Live sensors"),"0"],["PostgreSQL / Redis",t("Demo tarafından kullanılmıyor","Unused by demo")],
      [t("Suricata / Zeek","Suricata / Zeek"),t("Kapalı · gerçek motor kabulü açık","Off · real engine acceptance pending")],
      ["NORMAL",t("Ürün başlatıcısı ayrı","Separate product launcher")],
      ["FULL_SECURITY_LAB",t("Demo dışında ve ek kapılara bağlı","Separate lab with additional gates")],
      [t("Fixture SHA-256","Fixture SHA-256"),`<code class="mono">${esc(state.sha256)}</code>`],
    ]))}</div>`;
}

function missing() {
  return heading(t("Kayıt bulunamadı","Record not found"),t("Demo menüsünden mevcut bir kayıt seçin.","Choose an available record from the demo navigation."));
}

const views={overview,sensors,analysis,detections,incidents:incident,evidence,timeline,orbital,settings,status};
function render(moveFocus=false) {
  const selected=location.hash.slice(1).split("/");
  const [slug,id]=selected;
  document.documentElement.lang=language;
  document.querySelector(".skip").textContent=t("İçeriğe geç","Skip to content");
  if (closed) {
    app.innerHTML=`<div class="welcome"><header>${brand}</header><main id="content" tabindex="-1">
      <h1>${t("Demo kapatıldı", "Demo shut down")}</h1>
      <p>${t("Tercihleriniz saklandı. Bu pencereyi kapatabilirsiniz.", "Preferences are saved. You can close this window.")}</p></main></div>`;
  } else if (!state) {
    app.innerHTML=welcome(slug==="login");
  } else {
    const page=Object.hasOwn(views,slug)?slug:"overview";
    app.innerHTML=shell(page==="evidence"?"analysis":page,views[page](id));
    if (page==="analysis") setupFilters(state.data.observations,[t("Kanıt","Evidence"),t("Analiz","Analysis"),t("Sensör","Sensor"),t("Protokol","Protocol"),t("Zaman","Time")],
      o=>[routeLink("evidence/"+o.id,o.id),esc(o.run),esc(o.sensor),esc(o.kind),time(o.time)],
      o=>o.run,o=>[o.id,o.run,o.sensor,o.src,o.dst,o.kind,local(o.summary)].join(" "));
    if (page==="detections"&&!id) setupFilters(state.data.detections,[t("Tespit","Detection"),t("Önem","Severity"),t("Zaman","Time")],
      d=>[routeLink("detections/"+d.id,d.id+" · "+local(d.title)),pill(d.severity),time(d.time)],d=>d.severity,d=>d.id+" "+local(d.title));
    if (page==="incidents"&&!id) setupFilters(state.data.incidents,[t("Vaka","Incident"),t("Önem","Severity"),t("Durum","Status")],
      c=>[routeLink("incidents/"+c.id,c.id+" · "+local(c.title)),pill(c.severity),t("İnceleme","In review")],
      c=>c.severity,c=>c.id+" "+local(c.title));
    if (page==="orbital") setOrbit(id);
  }
  app.setAttribute("aria-busy","false");
  if (moveFocus) app.querySelector("h1")?.focus();
}

async function savePrefs(prefs) {
  await request("/api/preferences",prefs);
  state.preferences=prefs;
}

app.addEventListener("click", async event=>{
  const button=event.target.closest("button");
  if (!button || button.disabled) return;
  const action=Object.keys(button.dataset).find(key=>["login","stop","language","mark"].includes(key));
  if (!action) return;
  button.disabled=true;
  message("");
  try {
    if (action==="login") {
      if (!ticket) {
        message(t("Geçerli başlangıç anahtarı yok. Açık demoyu kapatıp Windows başlatıcısından tekrar açın.","No launch key. Close the existing demo and reopen it from the Windows launcher."));
        return;
      }
      await request("/api/login",{ticket});
      ticket=null;
      state=await request("/api/demo");
      language=state.preferences.language;
      location.hash="overview";
      render(true);
    } else if (action==="stop") {
      await request("/api/shutdown",{});
      closed=true;
      state=null;
      render(true);
    } else if (action==="language") {
      const next=t("en","tr");
      await savePrefs({...state.preferences,language:next});
      language=next;
      render(true);
    } else if (action==="mark") {
      const key=button.dataset.mark;
      const bookmarks=state.preferences.bookmarks.includes(key)?state.preferences.bookmarks.filter(id=>id!==key):[...state.preferences.bookmarks,key];
      await savePrefs({...state.preferences,bookmarks});
      render();
      document.querySelector("[data-mark]")?.focus();
    }
  } catch (error) {
    if (action==="login" && error.status===401) {
      message(t("Demo anahtarı geçersiz veya daha önce kullanılmış. Windows başlatıcısını yeniden açın.", "The demo key is invalid or has been used. Reopen the Windows launcher."));
    } else {
      message(t("Demo işlemi tamamlanamadı. Yerel başlatıcı penceresini kontrol edin.", "The demo action failed. Check the local launcher window."));
    }
  } finally {
    button.disabled=false;
  }
});

let routeSequence=0;
window.addEventListener("hashchange",async ()=>{
  const sequence=++routeSequence;
  if (location.hash==="#content") {
    app.querySelector("main")?.focus();
    return;
  }
  message("");
  if (location.hash==="#status"&&state) {
    try {
      const updated=await request("/api/demo");
      if (sequence===routeSequence && state) state.resources=updated.resources;
    } catch {
      if (sequence===routeSequence) message(t("Yeni kaynak ölçümü alınamadı.","Could not refresh resource measurements."));
    }
  }
  if(sequence===routeSequence) render(true);
});
document.querySelector(".skip").addEventListener("click",event=>{
  event.preventDefault();
  app.querySelector("main")?.focus();
});

(async ()=>{
  // The first launch is public. A reload in an authenticated tab may resume its cookie.
  if (!ticket) {
    try {
      state=await request("/api/demo");
      language=state.preferences.language;
    } catch (error) {
      if(error.status!==401) message(t("Demo verisi yüklenemedi.","Could not load the demo data."));
    }
  }
  render();
})();
