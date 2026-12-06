import { useEffect, useRef, useState } from "react";
import { Activity, AudioLines, ChevronDown, Command, Mic, MicOff, Send, Settings2, Sparkles, Waves } from "lucide-react";
import "./style.css";

type Message = { role: "you" | "arcana"; text: string };
const API = "http://127.0.0.1:8765";

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [status, setStatus] = useState("Connecting…");
  const [busy, setBusy] = useState(false);
  const [memories, setMemories] = useState<{id:number;text:string}[]>([]);
  const [settings,setSettings]=useState({accent:"#b49aff",voice_profile:"British Female",voice_style:"Natural",response_style:"Balanced",voice_enabled:false});
  const [draft, setDraft] = useState("");
  const [listening, setListening] = useState(false);
  const [activeTab, setActiveTab] = useState("Voice");
  const [accent, setAccent] = useState("#b49aff");
  const [cursor, setCursor] = useState({ x: 50, y: 42 });
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    async function connect() {
      for (let attempt = 0; attempt < 24 && !cancelled; attempt++) {
        try {
          const healthResponse = await fetch(`${API}/health`, { cache: "no-store" });
          if (!healthResponse.ok) throw new Error("Service is starting");
          const health = await healthResponse.json();
          const [settingsResponse, messagesResponse] = await Promise.all([
            fetch(`${API}/settings`),
            fetch(`${API}/messages`)
          ]);
          if (cancelled) return;
          if (settingsResponse.ok) {
            const nextSettings = await settingsResponse.json();
            setSettings(nextSettings);
            setAccent(nextSettings.accent || "#b49aff");
          }
          if (messagesResponse.ok) {
            const rows = await messagesResponse.json();
            setMessages(rows.map((m: any) => ({
              role: m.role === "user" ? "you" : "arcana",
              text: m.text
            })));
          }
          setStatus(health.ready ? "Arcana ready" : health.message);
          return;
        } catch {
          if (!cancelled) setStatus("Starting Arcana service…");
          await new Promise(resolve => setTimeout(resolve, 250));
        }
      }
      if (!cancelled) setStatus("Arcana service couldn't start. Check the service log.");
    }
    void connect();
    return () => { cancelled = true; };
  }, []);
  useEffect(() => {
    const node = endRef.current;
    if (node) node.scrollIntoView({ behavior: "smooth" });
    return undefined;
  }, [messages]);
  async function send() {
    const value = draft.trim();
    if (!value) return;
    setMessages(m => [...m, { role: "you", text: value }]); setDraft(""); setBusy(true);
    try { const res=await fetch(`${API}/chat`,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({text:value})}); const data=await res.json(); if(!res.ok) throw new Error(data.detail||"Request failed"); setMessages(m=>[...m,{role:"arcana",text:data.reply}]); }
    catch(e) { setMessages(m=>[...m,{role:"arcana",text:`Could not reach Arcana service: ${String(e)}`}]); } finally {setBusy(false)}
  }

  async function listenOnce(){setListening(true);try{const r=await fetch(`${API}/listen`,{method:"POST"});const d=await r.json();if(!r.ok)throw new Error(d.detail);setDraft(d.text);setStatus("Heard you");}catch(e){setStatus(String(e))}finally{setListening(false)}}
  async function openTab(tab:string){setActiveTab(tab);if(tab==="Memory"){try{setMemories(await (await fetch(`${API}/memories`)).json())}catch{}}}
  async function save(){try{const d=await (await fetch(`${API}/settings`,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(settings)})).json();setSettings(d);setAccent(d.accent);setStatus("Settings saved")}catch(e){setStatus(String(e))}}
  return <main className="app" style={{ "--accent": accent, "--mx": cursor.x + "%", "--my": cursor.y + "%" } as React.CSSProperties}
    onMouseMove={e => { const r = e.currentTarget.getBoundingClientRect(); setCursor({ x: ((e.clientX-r.left)/r.width)*100, y: ((e.clientY-r.top)/r.height)*100 }); }}>
    <div className="ambient" />
    <aside className="rail glass">
      <div className="brandMark"><Sparkles size={22}/></div>
      <div className="railRule"/>
      {["Voice", "Tools", "Memory", "Links"].map((tab, i) => <button key={tab} className={activeTab===tab?"nav active":"nav"} onClick={()=>openTab(tab)}><span>{[<AudioLines/>,<Command/>,<Waves/>,<Activity/>][i]}</span>{tab}</button>)}
      <button className="nav bottom" onClick={()=>openTab("Settings")}><Settings2/><span>Settings</span></button>
    </aside>
    <section className="workspace">
      <header className="topbar">
        <div><div className="wordmark">Arcana</div><div className="tagline">A voice that moves with you</div></div>
        <div className="connection"><i/> {status} <ChevronDown size={13}/></div>
      </header>
      {activeTab === "Voice" && <>
      <section className="core glass">
        <div className="sectionLabel">VOICE CORE <span>{listening?"LISTENING":"STANDBY"}</span></div>
        <div className={"orb "+(listening?"isListening":"")}><div className="orbRings"/><div className="orbCore"><Sparkles size={29} fill="currentColor"/></div><div className="orbit orbitA"/><div className="orbit orbitB"/></div>
        <div className="meters"><span><i className="cyan"/> YOU</span><span><i/> ARCANA</span><span><i className="pink"/> PC AUDIO</span></div>
      </section>
      <section className="conversation glass">
        <div className="chatHead"><h2>Conversation</h2><span>PRIVATE ON THIS DEVICE</span></div>
        {messages.length===0 ? <div className="empty">Your conversation will appear here.</div> :
          <div className="messages">{messages.map((m,i)=><article className={"message "+m.role} key={i}><b>{m.role==="you"?"YOU":"ARCANA"}</b><p>{m.text}</p></article>)}<div ref={endRef}/></div>}
        <div className="composer"><input value={draft} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>e.key==="Enter"&&send()} placeholder="Message Arcana…" aria-label="Message Arcana"/><button className="soft" onClick={listenOnce}>{listening?<MicOff/>:<Mic/>}<span>{listening?"STOP":"LISTEN"}</span></button><button className="send" onClick={send} disabled={busy}><Send/><span>{busy?"THINKING":"SEND"}</span></button></div>
      </section>
      </>}
      {activeTab === "Tools" && <section className="page-panel glass">
        <div className="page-heading"><div><span className="eyebrow">ARCANA UTILITIES</span><h2>Tools</h2><p>Tools connected to the local desktop service.</p></div></div>
        <div className="tool-card"><div className="tool-copy"><h3>Voice input</h3><p>Capture a spoken prompt and place its transcription in the chat composer.</p></div><button className="action-button" onClick={listenOnce} disabled={listening}>{listening ? "Listening…" : "Start listening"}</button></div>
        <div className="tool-card"><div className="tool-copy"><h3>Service status</h3><p>{status}</p></div><button className="action-button secondary" onClick={async()=>{try{const r=await fetch(API+"/health");const d=await r.json();setStatus(d.ready?"Arcana ready":d.message)}catch(e){setStatus(String(e))}}}>Check status</button></div>
      </section>}
      {activeTab === "Memory" && <section className="page-panel glass">
        <div className="page-heading"><div><span className="eyebrow">LOCAL KNOWLEDGE</span><h2>Memory</h2><p>Memories stored by Arcana on this device.</p></div><button className="action-button secondary" onClick={async()=>{try{setMemories(await (await fetch(API+"/memories")).json())}catch(e){setStatus(String(e))}}}>Refresh</button></div>
        {memories.length===0 ? <div className="empty-page">No saved memories were returned by the local service.</div> : <div className="memory-list">{memories.map(memory=><article className="memory-item" key={memory.id}><span>MEMORY #{memory.id}</span><p>{memory.text}</p></article>)}</div>}
      </section>}
      {activeTab === "Links" && <section className="page-panel glass">
        <div className="page-heading"><div><span className="eyebrow">CONNECTIONS</span><h2>Links</h2><p>Local service routes used by this desktop build.</p></div></div>
        <div className="link-list">{[["/health","Service readiness"],["/chat","Send a chat message"],["/messages","Conversation history"],["/memories","Stored memories"],["/settings","Arcana preferences"],["/listen","Microphone transcription"]].map(([path,description])=><div className="link-row" key={path}><div><b>{path}</b><span>{description}</span></div></div>)}</div>
        <p className="local-note">Local service address: {API}. These routes are not public website links.</p>
      </section>}
      {activeTab === "Settings" && <section className="page-panel glass">
        <div className="page-heading"><div><span className="eyebrow">PERSONALISE ARCANA</span><h2>Settings</h2><p>Preferences saved by the local Arcana service.</p></div></div>
        <div className="settings-grid">
          <label>Accent colour<input type="color" value={settings.accent||accent} onChange={e=>{setSettings(s=>({...s,accent:e.target.value}));setAccent(e.target.value)}}/></label>
          <label>Voice profile<select value={settings.voice_profile} onChange={e=>setSettings(s=>({...s,voice_profile:e.target.value}))}><option>British Female</option><option>British Male</option><option>American Female</option><option>American Male</option></select></label>
          <label>Voice style<select value={settings.voice_style} onChange={e=>setSettings(s=>({...s,voice_style:e.target.value}))}><option>Natural</option><option>Expressive</option><option>Calm</option></select></label>
          <label>Response style<select value={settings.response_style} onChange={e=>setSettings(s=>({...s,response_style:e.target.value}))}><option>Balanced</option><option>Concise</option><option>Detailed</option></select></label>
        </div>
        <label className="toggle-row"><span><b>Spoken responses</b><small>Allow Arcana to speak replies aloud. This may make additional provider requests.</small></span><input type="checkbox" checked={settings.voice_enabled} onChange={e=>setSettings(s=>({...s,voice_enabled:e.target.checked}))}/></label>
        <div className="settings-actions"><button className="action-button" onClick={save}>Save settings</button></div>
      </section>}
      <footer><span>Arcana <em>is here when you need her.</em></span><button onClick={()=>setAccent(accent==="#b49aff"?"#83e7e4":"#b49aff")}>CHANGE ACCENT</button></footer>
    </section>
  </main>;
}