import { useEffect, useState, type ReactNode } from "react";
import { CalendarClock, CheckCircle2, Clock3, ExternalLink, Globe2, HardDrive, Monitor, Plus, RefreshCw, Trash2, Cpu, MemoryStick, Timer, ShieldCheck } from "lucide-react";

const API = "http://127.0.0.1:8765";
type Task = { id: number; title: string; due_at: string | null; priority: string; completed: boolean; created_at: string; recurrence?: string };
type NewsItem = { title: string; source: string; link: string; published: string; summary: string };
type DesktopStatus = { platform: string; hostname: string; cpu_percent: number | null; memory_percent: number | null; memory_used_gb: number | null; memory_total_gb: number | null; disk_free_gb: number; disk_total_gb: number; process_count?: number; cpu_cores?: number; cpu_threads?: number; battery_percent?: number | null; battery_plugged?: boolean | null; network_sent_mb?: number; network_received_mb?: number; boot_time?: string; gpu_name?: string | null; gpu_percent?: number | null; gpu_memory_used_mb?: number | null; gpu_memory_total_mb?: number | null; gpus?: {name:string}[]; disk_volumes?: {device:string;mountpoint:string;filesystem:string;used_gb:number;free_gb:number;total_gb:number;percent:number}[]; cpu_frequency_mhz?: number | null; battery_seconds_left?: number | null; cpu_per_core_percent?: number[]; disk_read_mb?: number; disk_write_mb?: number; sampled_at?: string };

function PageHeader({ eyebrow, title, subtitle, action }: { eyebrow: string; title: string; subtitle: string; action?: ReactNode }) {
  return <div className="page-title"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{subtitle}</p></div>{action}</div>;
}

export function Workspace({ tab }: { tab: string }) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [taskTitle, setTaskTitle] = useState("");
  const [notificationStatus, setNotificationStatus] = useState("Notifications not enabled");
  const [taskDue, setTaskDue] = useState("");
  const [priority, setPriority] = useState("Normal");
  const [recurrence, setRecurrence] = useState("None");
  const [newsQuery, setNewsQuery] = useState("");
  const [newsSource, setNewsSource] = useState("");
  const [weatherCity, setWeatherCity] = useState("Bengaluru");
  const [weather, setWeather] = useState<any>(null);
  const [weatherError, setWeatherError] = useState("");
  const [calcExpression, setCalcExpression] = useState("");
  const [calcResult, setCalcResult] = useState("");
  const [worldZone, setWorldZone] = useState("Asia/Kolkata");
  const [webQuery, setWebQuery] = useState("");
  const [webResults, setWebResults] = useState<any[]>([]);
  const [webError, setWebError] = useState("");
  const [unitValue, setUnitValue] = useState("1");
  const [unitType, setUnitType] = useState("km-mi");
  const [news, setNews] = useState<NewsItem[]>([]);
  const [newsBriefing, setNewsBriefing] = useState("");
  const [newsBriefingError, setNewsBriefingError] = useState("");
  const [newsBriefingSources, setNewsBriefingSources] = useState<any[]>([]);
  const [aiSearchSummary, setAiSearchSummary] = useState("");
  const [aiSearchSources, setAiSearchSources] = useState<any[]>([]);
  const [newsBusy, setNewsBusy] = useState(false);
  const [newsCategory, setNewsCategory] = useState("Top");
  const [newsError, setNewsError] = useState("");
  const [desktop, setDesktop] = useState<DesktopStatus | null>(null);
  const [desktopError, setDesktopError] = useState("");
  const [seconds, setSeconds] = useState(0);
  const [timerRunning, setTimerRunning] = useState(false);
  const [wallpaper, setWallpaper] = useState(() => localStorage.getItem("arcana-wallpaper") || "");
  const [wallpaperPreset, setWallpaperPreset] = useState(() => localStorage.getItem("arcana-wallpaper-preset") || "");
  const [wallpaperDim, setWallpaperDim] = useState(() => Number(localStorage.getItem("arcana-wallpaper-dim") || "72"));
  const [wallpaperBlur, setWallpaperBlur] = useState(() => Number(localStorage.getItem("arcana-wallpaper-blur") || "0"));

  async function loadTasks() {
    try { const r = await fetch(`${API}/tasks`); if (r.ok) setTasks(await r.json()); }
    catch { /* The main status indicator reports service connectivity. */ }
  }
  async function enableNotifications() {
    if (!("Notification" in window)) { setNotificationStatus("Desktop notifications are unavailable in this WebView."); return; }
    const permission = await Notification.requestPermission();
    setNotificationStatus(permission === "granted" ? "Notifications enabled while Arcana is open" : "Notification permission was not granted");
  }
  async function addTask() {
    if (!taskTitle.trim()) return;
    const r = await fetch(`${API}/tasks`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title: taskTitle.trim(), due_at: taskDue || null, priority, recurrence }) });
    if (r.ok) { setTaskTitle(""); setTaskDue(""); setPriority("Normal"); setRecurrence("None"); await loadTasks(); }
  }
  async function toggleTask(task: Task) {
    await fetch(`${API}/tasks/${task.id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ completed: !task.completed }) });
    await loadTasks();
  }
  async function deleteTask(id: number) {
    await fetch(`${API}/tasks/${id}`, { method: "DELETE" }); await loadTasks();
  }
  async function loadNews(category = newsCategory, query = newsQuery, source = newsSource) {
    setNewsBusy(true); setNewsError("");
    try { const r = await fetch(`${API}/news?category=${encodeURIComponent(category)}&query=${encodeURIComponent(query)}&source=${encodeURIComponent(source)}`); const data = await r.json(); if (!r.ok) throw new Error(data.detail || "News unavailable"); setNews(data.items || []);
      setNewsBriefing(""); setNewsBriefingError(""); setNewsBriefingSources([]);
      if ((data.items || []).length) {
        try {
          const summaryResponse = await fetch(API + "/ai/summarize", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ kind: "news", items: data.items.slice(0, 8).map((item: NewsItem) => ({ title: item.title, link: item.link, source: item.source, snippet: item.summary })) }) });
          const summaryData = await summaryResponse.json();
          if (summaryResponse.ok) { setNewsBriefing(summaryData.summary || ""); setNewsBriefingSources(summaryData.sources || []); }
          else setNewsBriefingError(summaryData.detail || "AI briefing unavailable");
        } catch { setNewsBriefingError("AI briefing unavailable; headlines are still shown."); }
      } }
    catch (e) { setNewsError(String(e)); }
    finally { setNewsBusy(false); }
  }
  async function loadDesktop() {
    setDesktopError("");
    try { const r = await fetch(`${API}/desktop/vitals`); const data = await r.json(); if (!r.ok) throw new Error(data.detail || "Desktop status unavailable"); setDesktop(data); }
    catch (e) { setDesktopError(String(e)); }
  }
  async function launchApp(app: string) {
    try { const r = await fetch(API + "/automation/launch", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ app }) }); const data = await r.json(); if (!r.ok) throw new Error(data.detail || "Could not launch app"); }
    catch (e) { setDesktopError(String(e)); }
  }

  useEffect(() => {
    if (tab !== "Tasks") return;
    const id = window.setInterval(() => void loadTasks(), 60000);
    return () => window.clearInterval(id);
  }, [tab]);
  useEffect(() => {
    if (tab === "Tasks" && "Notification" in window && Notification.permission === "granted") {
      const notified = new Set<string>(JSON.parse(localStorage.getItem("arcana-notified-tasks") || "[]"));
      const now = Date.now();
      tasks.forEach(task => {
        const key = String(task.id) + ":" + String(task.due_at || "");
        if (!task.completed && task.due_at && new Date(task.due_at).getTime() <= now && !notified.has(key)) {
          new Notification("Arcana reminder", { body: task.title });
          notified.add(key);
        }
      });
      localStorage.setItem("arcana-notified-tasks", JSON.stringify([...notified]));
    }
  }, [tasks, tab]);
  async function loadWeather(city = weatherCity) {
    setWeatherError("");
    try { const r = await fetch(API + "/weather?city=" + encodeURIComponent(city)); const data = await r.json(); if (!r.ok) throw new Error(data.detail || "Weather unavailable"); setWeather(data); }
    catch (e) { setWeatherError(String(e)); }
  }
  async function calculate() {
    try { const r = await fetch(API + "/calculate?expression=" + encodeURIComponent(calcExpression)); const data = await r.json(); if (!r.ok) throw new Error(data.detail || "Calculation failed"); setCalcResult(String(data.result)); }
    catch (e) { setCalcResult(String(e)); }
  }
  async function searchWeb() {
    setWebError(""); setAiSearchSummary(""); setAiSearchSources([]);
    try {
      const r = await fetch(API + "/ai/search?q=" + encodeURIComponent(webQuery));
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || "AI search failed");
      setWebResults(data.results || []);
      setAiSearchSummary(data.summary || "");
      setAiSearchSources(data.sources || []);
    } catch (e) {
      setWebError(String(e));
      try {
        const fallback = await fetch(API + "/search?q=" + encodeURIComponent(webQuery));
        const fallbackData = await fallback.json();
        if (fallback.ok) setWebResults(fallbackData.results || []);
      } catch { /* Keep the visible search error. */ }
    }
  }
  function convertUnit() {
    const value = Number(unitValue);
    const factors: Record<string, (n:number)=>number> = {
      "km-mi": n=>n*0.621371, "mi-km": n=>n/0.621371,
      "kg-lb": n=>n*2.20462, "lb-kg": n=>n/2.20462,
      "cm-in": n=>n/2.54, "in-cm": n=>n*2.54,
      "c-f": n=>(n*9/5)+32, "f-c": n=>(n-32)*5/9
    };
    return Number.isFinite(value) ? String(Number(factors[unitType](value).toFixed(4))) : "Enter a valid number";
  }
  useEffect(() => {
    if (tab === "Desktop") {
      const id = window.setInterval(() => void loadDesktop(), 5000);
      return () => window.clearInterval(id);
    }
  }, [tab]);
  useEffect(() => {
    if (tab === "Tasks") void loadTasks();
    if (tab === "News") void loadNews(newsCategory);
    if (tab === "Desktop" || tab === "Remote") void loadDesktop();
    if (tab === "Utilities") void loadWeather();
  }, [tab, newsCategory]);
  useEffect(() => {
    if (!timerRunning) return;
    const id = window.setInterval(() => setSeconds(s => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [timerRunning]);

  function saveWallpaper(file?: File) {
    if (!file) return;
    if (!file.type.startsWith("image/")) return;
    if (file.size > 8 * 1024 * 1024) { alert("Choose an image smaller than 8 MB."); return; }
    const reader = new FileReader();
    reader.onload = () => {
      const value = String(reader.result || "");
      localStorage.setItem("arcana-wallpaper", value);
      localStorage.removeItem("arcana-wallpaper-preset");
      setWallpaperPreset("");
      setWallpaper(value);
      document.documentElement.style.setProperty("--arcana-wallpaper", `url("${value}")`);
    };
    reader.readAsDataURL(file);
  }
  useEffect(() => {
    if (wallpaperPreset) document.documentElement.style.setProperty("--arcana-wallpaper", wallpaperPreset);
    else if (wallpaper) document.documentElement.style.setProperty("--arcana-wallpaper", `url("${wallpaper}")`);
    else document.documentElement.style.removeProperty("--arcana-wallpaper");
    document.documentElement.style.setProperty("--wallpaper-dim", String(wallpaperDim / 100));
    document.documentElement.style.setProperty("--wallpaper-blur", wallpaperBlur + "px");
  }, [wallpaper, wallpaperPreset, wallpaperDim, wallpaperBlur]);

  if (tab === "Search") return <section className="content-page">
    <PageHeader eyebrow="THE OPEN WEB" title="Web search" subtitle="Search the web and open results in your browser."/>
    <div className="settings-card task-create"><div className="task-create-row"><input value={webQuery} onChange={e => setWebQuery(e.target.value)} onKeyDown={e => { if (e.key === "Enter") void searchWeb(); }} placeholder="Search anything…"/><button className="primary-button" onClick={() => void searchWeb()}>Search web</button></div></div>
    {webError && <div className="workspace-warning">{webError}</div>}
    {aiSearchSummary && <article className="settings-card ai-briefing"><span className="eyebrow">ARCANA AI BRIEFING</span><h2>What the sources say</h2><p>{aiSearchSummary}</p><div className="ai-source-list">{aiSearchSources.map((source:any)=><a key={source.number} href={source.url} target="_blank" rel="noreferrer">[{source.number}] {source.title} <ExternalLink size={12}/></a>)}</div></article>}
    <div className="news-grid">{webResults.map((item,i)=><article className="news-card" key={item.link || i}><h2>{item.title}</h2><p>{item.snippet}</p><a href={item.link} target="_blank" rel="noreferrer">Open result <ExternalLink size={13}/></a></article>)}</div>
  </section>;

  if (tab === "Tasks") return <section className="content-page">
    <PageHeader eyebrow="YOUR DAY, ORGANISED" title="Tasks & reminders" subtitle="Create tasks and keep track of what needs doing." action={<div className="inline-actions"><button className="secondary-button" onClick={() => void enableNotifications()}>Enable reminders</button><button className="secondary-button" onClick={() => void loadTasks()}><RefreshCw size={15}/> Refresh</button></div>}/>
    <div className="settings-card task-create">
      <input value={taskTitle} onChange={e => setTaskTitle(e.target.value)} onKeyDown={e => { if (e.key === "Enter") void addTask(); }} placeholder="What needs to get done?"/>
      <div className="task-create-row"><label>Due date <input type="datetime-local" value={taskDue} onChange={e => setTaskDue(e.target.value)}/></label><label>Priority <select value={priority} onChange={e => setPriority(e.target.value)}><option>Low</option><option>Normal</option><option>High</option></select></label><label>Repeat <select value={recurrence} onChange={e => setRecurrence(e.target.value)}><option>None</option><option>Daily</option><option>Weekly</option></select></label><button className="primary-button" onClick={() => void addTask()}><Plus size={16}/> Add task</button></div>
    </div>
    <div className="task-list">{tasks.map(task => <article className={`task-item ${task.completed ? "done" : ""}`} key={task.id}><button className="task-check" onClick={() => void toggleTask(task)} aria-label="Toggle task"><CheckCircle2 size={19}/></button><div className="task-main"><strong>{task.title}</strong><span>{task.due_at ? new Date(task.due_at).toLocaleString() : "No due date"} · {task.priority} priority{task.recurrence && task.recurrence !== "None" ? " · " + task.recurrence : ""}</span></div><button className="delete-button" onClick={() => void deleteTask(task.id)} title="Delete task"><Trash2 size={15}/></button></article>)}{tasks.length === 0 && <div className="empty-state">No tasks yet. Add your first task above.</div>}</div>
    <p className="workspace-note">{notificationStatus}. Dated reminders are also registered with Windows Task Scheduler where supported, so they can fire while Arcana is closed. Daily and weekly repeats are supported.</p>
  </section>;

  if (tab === "News") return <section className="content-page">
    <PageHeader eyebrow="THE WORLD, IN CONTEXT" title="News centre" subtitle="Latest headlines from multiple news categories." action={<button className="secondary-button" onClick={() => void loadNews()} disabled={newsBusy}><RefreshCw size={15}/> {newsBusy ? "Refreshing…" : "Refresh"}</button>}/>
    <div className="news-categories">{["Top", "India", "World", "Technology", "Science", "Business", "Health"].map(category => <button key={category} className={newsCategory === category ? "selected" : ""} onClick={() => { setNewsCategory(category); void loadNews(category); }}>{category}</button>)}</div>
    <div className="task-create-row news-search"><label>Search headlines <input value={newsQuery} onChange={e => setNewsQuery(e.target.value)} onKeyDown={e => { if (e.key === "Enter") void loadNews(newsCategory); }} placeholder="Search a topic or event"/></label><label>Publisher <input value={newsSource} onChange={e => setNewsSource(e.target.value)} onKeyDown={e => { if (e.key === "Enter") void loadNews(newsCategory); }} placeholder="e.g. BBC, Reuters"/></label><button className="primary-button" onClick={() => void loadNews(newsCategory)}>Search</button></div>
    {newsError && <div className="workspace-warning">{newsError}</div>}
    {newsBriefing && <article className="settings-card ai-briefing"><span className="eyebrow">ARCANA AI NEWS BRIEFING</span><h2>Key points across today's headlines</h2><p>{newsBriefing}</p><div className="ai-source-list">{newsBriefingSources.map((source:any)=><a key={source.number} href={source.url} target="_blank" rel="noreferrer">[{source.number}] {source.source || source.title} <ExternalLink size={12}/></a>)}</div></article>}
    {newsBriefingError && <p className="workspace-note">{newsBriefingError}</p>}
    <div className="news-grid">{news.map((item, i) => <article className="news-card" key={item.link || i}><span className="eyebrow">{item.source} · {item.published}</span><h2>{item.title}</h2>{item.summary && <p>{item.summary}</p>}<a href={item.link} target="_blank" rel="noreferrer">Read original <ExternalLink size={13}/></a></article>)}{!news.length && !newsBusy && !newsError && <div className="empty-state">No headlines loaded yet.</div>}</div>
    <p className="workspace-note">Headlines are fetched from Google News RSS. Always open the original publisher for full reporting and context.</p>
  </section>;

  if (tab === "Utilities") return <section className="content-page">
    <PageHeader eyebrow="QUICK TOOLS" title="Utilities" subtitle="Small tools that are always within reach."/>
    <div className="utility-grid">
      <article className="settings-card utility-card"><Globe2 size={22}/><h2>Weather</h2><div className="task-create-row"><input value={weatherCity} onChange={e => setWeatherCity(e.target.value)} placeholder="City"/><button className="secondary-button" onClick={() => void loadWeather()}>Check</button></div>{weatherError && <p>{weatherError}</p>}{weather && <><strong className="timer-display">{weather.current.temperature_2m}°C</strong><p>{weather.city}, {weather.country} · Feels like {weather.current.apparent_temperature}°C · Humidity {weather.current.relative_humidity_2m}% · Wind {weather.current.wind_speed_10m} km/h</p></>}</article>
      <article className="settings-card utility-card"><h2>Unit converter</h2><input value={unitValue} onChange={e => setUnitValue(e.target.value)} placeholder="Value"/><select value={unitType} onChange={e => setUnitType(e.target.value)}><option value="km-mi">Kilometres → Miles</option><option value="mi-km">Miles → Kilometres</option><option value="kg-lb">Kilograms → Pounds</option><option value="lb-kg">Pounds → Kilograms</option><option value="cm-in">Centimetres → Inches</option><option value="in-cm">Inches → Centimetres</option><option value="c-f">Celsius → Fahrenheit</option><option value="f-c">Fahrenheit → Celsius</option></select><strong className="timer-display">{convertUnit()}</strong></article>
      <article className="settings-card utility-card"><h2>Calculator</h2><input value={calcExpression} onChange={e => setCalcExpression(e.target.value)} onKeyDown={e => { if (e.key === "Enter") void calculate(); }} placeholder="e.g. (125 * 4) / 5"/><button className="primary-button" onClick={() => void calculate()}>Calculate</button>{calcResult && <strong className="timer-display">{calcResult}</strong>}</article>
      <article className="settings-card utility-card"><Timer size={22}/><h2>Stopwatch</h2><strong className="timer-display">{String(Math.floor(seconds / 3600)).padStart(2,"0")}:{String(Math.floor(seconds / 60) % 60).padStart(2,"0")}:{String(seconds % 60).padStart(2,"0")}</strong><div className="inline-actions"><button className="primary-button" onClick={() => setTimerRunning(v => !v)}>{timerRunning ? "Pause" : "Start"}</button><button className="secondary-button" onClick={() => { setTimerRunning(false); setSeconds(0); }}>Reset</button></div></article>
      <article className="settings-card utility-card"><Clock3 size={22}/><h2>World clock</h2><strong className="timer-display">{new Intl.DateTimeFormat(undefined,{timeZone:worldZone,hour:"2-digit",minute:"2-digit",second:"2-digit"}).format(new Date())}</strong><select value={worldZone} onChange={e => setWorldZone(e.target.value)}><option value="Asia/Kolkata">Bengaluru / Mumbai</option><option value="Europe/London">London</option><option value="America/New_York">New York</option><option value="America/Los_Angeles">Los Angeles</option><option value="Asia/Tokyo">Tokyo</option><option value="Asia/Singapore">Singapore</option><option value="Australia/Sydney">Sydney</option></select></article>
      <article className="settings-card utility-card"><CalendarClock size={22}/><h2>Today's date</h2><strong className="timer-display">{new Date().toLocaleDateString(undefined,{weekday:"short",day:"numeric",month:"short",year:"numeric"})}</strong></article>
      <article className="settings-card utility-card"><Globe2 size={22}/><h2>Quick links</h2><a href="https://www.google.com" target="_blank" rel="noreferrer">Google <ExternalLink size={13}/></a><a href="https://calendar.google.com" target="_blank" rel="noreferrer">Calendar <ExternalLink size={13}/></a></article>
    </div>
  </section>;

  if (tab === "Desktop" || tab === "Remote") return <section className="content-page">
    <PageHeader eyebrow="ARCANA CONNECT" title={tab === "Desktop" ? "Desktop awareness" : "Remote access"} subtitle={tab === "Desktop" ? "A local overview of this Windows computer." : "Secure device pairing and remote sessions are the next connection layer."} action={<button className="secondary-button" onClick={() => void loadDesktop()}><RefreshCw size={15}/> Refresh</button>}/>
    {desktopError && <div className="workspace-warning">{desktopError}</div>}
    {desktop && <><div className="desktop-summary"><div className="settings-card"><Monitor/><span>Computer</span><strong>{desktop.hostname}</strong><small>{desktop.platform}</small></div><div className="settings-card"><Cpu/><span>CPU usage</span><strong>{desktop.cpu_percent == null ? "Unavailable" : `${desktop.cpu_percent}%`}</strong><small>{desktop.cpu_frequency_mhz ? `${desktop.cpu_frequency_mhz} MHz` : "Live processor load"}</small></div><div className="settings-card"><Monitor/><span>GPU usage</span><strong>{desktop.gpu_percent == null ? "Unavailable" : `${desktop.gpu_percent}%`}</strong><small>{desktop.gpu_name || "GPU utilization counter unavailable"}{desktop.gpu_memory_used_mb != null ? ` · ${desktop.gpu_memory_used_mb}/${desktop.gpu_memory_total_mb} MB` : ""}</small></div><div className="settings-card"><MemoryStick/><span>Memory</span><strong>{desktop.memory_percent == null ? "Unavailable" : `${desktop.memory_percent}%`}</strong><small>{desktop.memory_used_gb == null ? "" : `${desktop.memory_used_gb} / ${desktop.memory_total_gb} GB`}</small></div><div className="settings-card"><HardDrive/><span>Disk free</span><strong>{desktop.disk_free_gb} GB</strong><small>of {desktop.disk_total_gb} GB</small></div><div className="settings-card"><Monitor/><span>Processes</span><strong>{desktop.process_count ?? "—"}</strong><small>{desktop.cpu_cores ?? "—"} cores / {desktop.cpu_threads ?? "—"} threads</small></div><div className="settings-card"><Clock3/><span>Battery</span><strong>{desktop.battery_percent == null ? "Unavailable" : desktop.battery_percent + "%"}</strong><small>{desktop.battery_percent == null ? "No battery detected" : desktop.battery_plugged ? "Plugged in" : "On battery"}{desktop.battery_seconds_left != null ? ` · ${Math.floor(desktop.battery_seconds_left / 3600)}h ${Math.floor((desktop.battery_seconds_left % 3600) / 60)}m left` : ""}</small></div><div className="settings-card"><Globe2/><span>Network sent / received</span><strong>{desktop.network_sent_mb ?? "—"} MB</strong><small>{desktop.network_received_mb ?? "—"} MB</small></div></div>{desktop.cpu_per_core_percent?.length ? <div className="settings-card disk-volumes"><h2>CPU core activity</h2><div className="disk-volume">{desktop.cpu_per_core_percent.map((value,index)=><div key={index} style={{display:"grid",gridTemplateColumns:"76px 1fr 48px",gap:12,alignItems:"center",marginBottom:10}}><strong>Core {index+1}</strong><div className="disk-meter"><i style={{width:Math.max(0,Math.min(100,value))+"%"}}/></div><span>{value.toFixed(0)}%</span></div>)}</div><p className="workspace-note">Disk I/O totals: {desktop.disk_read_mb ?? "—"} MB read · {desktop.disk_write_mb ?? "—"} MB written</p><p className="workspace-note">Last sampled: {desktop.sampled_at ? new Date(desktop.sampled_at).toLocaleTimeString() : "—"}</p></div> : null}{desktop.disk_volumes?.length ? <div className="settings-card disk-volumes"><h2>Storage volumes</h2>{desktop.disk_volumes.map((volume:any)=><div className="disk-volume" key={volume.mountpoint}><div><strong>{volume.mountpoint}</strong><span>{volume.used_gb} GB used · {volume.free_gb} GB free of {volume.total_gb} GB</span></div><div className="disk-meter"><i style={{width: volume.percent + "%"}}/></div></div>)}</div> : null}</>}
    <div className="settings-card remote-status"><ShieldCheck size={23}/><div><strong>{tab === "Desktop" ? "Local monitoring is active" : "Remote pairing is not configured"}</strong><p>{tab === "Desktop" ? "This page reads basic system metrics from the local Arcana service. It does not capture your screen." : "Remote viewing and control require an authenticated pairing flow, encrypted transport, and explicit session approval. No remote port is exposed by this build."}</p></div></div>
    {tab === "Desktop" && <div className="settings-card utility-card"><h2>Quick launch</h2><p>Only these approved local apps can be opened by Arcana.</p><div className="inline-actions">{["calculator","notepad","paint","explorer","settings"].map(app => <button className="secondary-button" key={app} onClick={() => void launchApp(app)}>{app[0].toUpperCase()+app.slice(1)}</button>)}</div></div>}
    <p className="workspace-note">System metrics refresh every five seconds while this page is open. App launching is restricted to the approved list. Screen capture and remote keyboard/mouse control remain disabled until secure pairing and session consent are implemented.</p>
  </section>;

  if (tab === "Integrations") return <section className="content-page">
    <PageHeader eyebrow="CONNECTED WORKSPACE" title="Integrations" subtitle="Open your services here. Secure account linking will be added through official OAuth flows."/>
    <div className="integration-grid">{[{name:"Gmail",url:"https://mail.google.com",desc:"Email and inbox"},{name:"Google Calendar",url:"https://calendar.google.com",desc:"Events and schedules"},{name:"Google Drive",url:"https://drive.google.com",desc:"Cloud files"},{name:"Google Docs",url:"https://docs.google.com",desc:"Documents"},{name:"Google Tasks",url:"https://tasks.google.com",desc:"To-do lists"},{name:"Instagram",url:"https://www.instagram.com",desc:"Social account"}].map(item => <a className="integration-card" href={item.url} target="_blank" rel="noreferrer" key={item.name}><div><strong>{item.name}</strong><span>{item.desc}</span></div><ExternalLink size={16}/></a>)}</div>
    <div className="settings-card remote-status"><ShieldCheck size={22}/><div><strong>Account connections are not yet authorised</strong><p>These are safe shortcuts for now. Arcana does not have access to your inbox, files, calendar or Instagram account through these links.</p></div></div>
  </section>;

  if (tab === "Appearance") return <section className="content-page">
    <PageHeader eyebrow="MAKE IT YOURS" title="Custom appearance" subtitle="Choose a wallpaper and tune how strongly it shows through."/>
    <div className="settings-card wallpaper-card"><div><strong>Desktop background</strong><p>Images stay on this device. JPG, PNG or WebP, up to 8 MB.</p></div><label className="primary-button wallpaper-upload">Choose image<input type="file" accept="image/*" onChange={e => saveWallpaper(e.target.files?.[0])}/></label></div>
    <div className="settings-card wallpaper-card"><div><strong>Built-in backgrounds</strong><p>Choose a subtle Arcana gradient, or upload your own image above.</p></div><div className="inline-actions"><button className="secondary-button" onClick={() => { const p = "linear-gradient(135deg,#111827 0%,#312e81 55%,#0f172a 100%)"; localStorage.setItem("arcana-wallpaper-preset",p); localStorage.removeItem("arcana-wallpaper"); setWallpaper(""); setWallpaperPreset(p); }}>Midnight</button><button className="secondary-button" onClick={() => { const p = "radial-gradient(ellipse at 20% 20%,#164e63 0%,#0f172a 55%,#09090f 100%)"; localStorage.setItem("arcana-wallpaper-preset",p); localStorage.removeItem("arcana-wallpaper"); setWallpaper(""); setWallpaperPreset(p); }}>Deep ocean</button><button className="secondary-button" onClick={() => { const p = "linear-gradient(135deg,#27272a 0%,#581c87 48%,#111827 100%)"; localStorage.setItem("arcana-wallpaper-preset",p); localStorage.removeItem("arcana-wallpaper"); setWallpaper(""); setWallpaperPreset(p); }}>Amethyst</button></div></div>
    <div className="settings-card wallpaper-card"><div><strong>Background dimming</strong><p>Adjust readability over your wallpaper.</p></div><label className="wallpaper-slider"><span>{wallpaperDim}%</span><input type="range" min="25" max="95" value={wallpaperDim} onChange={e => { setWallpaperDim(Number(e.target.value)); localStorage.setItem("arcana-wallpaper-dim", e.target.value); }}/></label></div>
    <div className="settings-card wallpaper-card"><div><strong>Background blur</strong><p>Soften the wallpaper without blurring the Arcana interface.</p></div><label className="wallpaper-slider"><span>{wallpaperBlur}px</span><input type="range" min="0" max="18" value={wallpaperBlur} onChange={e => { setWallpaperBlur(Number(e.target.value)); localStorage.setItem("arcana-wallpaper-blur", e.target.value); }}/></label></div>
    {wallpaper && <div className="settings-card wallpaper-preview" style={{backgroundImage:`linear-gradient(#09090dcc,#09090dcc),url("${wallpaper}")`}}>Custom wallpaper is active<button className="secondary-button" onClick={() => { localStorage.removeItem("arcana-wallpaper"); localStorage.removeItem("arcana-wallpaper-preset"); setWallpaper(""); setWallpaperPreset(""); }}>Remove wallpaper</button></div>}
  </section>;

  return null;
}
