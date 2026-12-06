import { useEffect, useRef, useState } from "react";
import { Activity, AudioLines, ChevronDown, Command, Mic, MicOff, Send, Settings2, Sparkles, Waves } from "lucide-react";
import "./style.css";

type Message = { role: "you" | "arcana"; text: string };
const starters: Message[] = [
  { role: "arcana", text: "Good to see you. I’m Arcana. What would you like to work on?" }
];

export default function App() {
  const [messages, setMessages] = useState(starters);
  const [draft, setDraft] = useState("");
  const [listening, setListening] = useState(false);
  const [activeTab, setActiveTab] = useState("Voice");
  const [accent, setAccent] = useState("#b49aff");
  const [cursor, setCursor] = useState({ x: 50, y: 42 });
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), [messages]);
  function send() {
    const value = draft.trim();
    if (!value) return;
    setMessages(m => [...m, { role: "you", text: value }]);
    setDraft("");
    // The UI scaffold is ready; assistant transport will be connected to the Python service next.
    setTimeout(() => setMessages(m => [...m, { role: "arcana", text: "I’m here. The desktop assistant connection is being wired up." }]), 350);
  }

  return <main className="app" style={{ "--accent": accent, "--mx": cursor.x + "%", "--my": cursor.y + "%" } as React.CSSProperties}
    onMouseMove={e => { const r = e.currentTarget.getBoundingClientRect(); setCursor({ x: ((e.clientX-r.left)/r.width)*100, y: ((e.clientY-r.top)/r.height)*100 }); }}>
    <div className="ambient" />
    <aside className="rail glass">
      <div className="brandMark"><Sparkles size={22}/></div>
      <div className="railRule"/>
      {["Voice", "Tools", "Memory", "Links"].map((tab, i) => <button key={tab} className={activeTab===tab?"nav active":"nav"} onClick={()=>setActiveTab(tab)}><span>{[<AudioLines/>,<Command/>,<Waves/>,<Activity/>][i]}</span>{tab}</button>)}
      <button className="nav bottom" onClick={()=>setActiveTab("Settings")}><Settings2/><span>Settings</span></button>
    </aside>
    <section className="workspace">
      <header className="topbar">
        <div><div className="wordmark">Arcana</div><div className="tagline">A voice that moves with you</div></div>
        <div className="connection"><i/> Ready to connect <ChevronDown size={13}/></div>
      </header>
      <section className="core glass">
        <div className="sectionLabel">VOICE CORE <span>{listening?"LISTENING":"STANDBY"}</span></div>
        <div className={"orb "+(listening?"isListening":"")}><div className="orbRings"/><div className="orbCore"><Sparkles size={29} fill="currentColor"/></div><div className="orbit orbitA"/><div className="orbit orbitB"/></div>
        <div className="meters"><span><i className="cyan"/> YOU</span><span><i/> ARCANA</span><span><i className="pink"/> PC AUDIO</span></div>
      </section>
      <section className="conversation glass">
        <div className="chatHead"><h2>Conversation</h2><span>PRIVATE ON THIS DEVICE</span></div>
        {messages.length===0 ? <div className="empty">Your conversation will appear here.</div> :
          <div className="messages">{messages.map((m,i)=><article className={"message "+m.role} key={i}><b>{m.role==="you"?"YOU":"ARCANA"}</b><p>{m.text}</p></article>)}<div ref={endRef}/></div>}
        <div className="composer"><input value={draft} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>e.key==="Enter"&&send()} placeholder="Message Arcana…" aria-label="Message Arcana"/><button className="soft" onClick={()=>setListening(!listening)}>{listening?<MicOff/>:<Mic/>}<span>{listening?"STOP":"LISTEN"}</span></button><button className="send" onClick={send}><Send/><span>SEND</span></button></div>
      </section>
      <footer><span>Arcana <em>is here when you need her.</em></span><button onClick={()=>setAccent(accent==="#b49aff"?"#83e7e4":"#b49aff")}>CHANGE ACCENT</button></footer>
    </section>
  </main>;
}