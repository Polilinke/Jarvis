import { useEffect, useRef, useState } from "react";
import {
  AudioLines, Bot, Check, ChevronDown, Clock3, Mic, MicOff, MessageCircle,
  Palette, Plus, Send, Settings2, Sparkles, Trash2, Volume2, VolumeX, Waves, X, Pencil, BrainCircuit, Folder,
  Newspaper, CalendarCheck, LayoutGrid, Monitor, Smartphone, AppWindow, Search, Music2
} from "lucide-react";
import "./style.css";
import { Workspace } from "./Workspace";
import { ArcanaPixelFace } from "./ArcanaPixelFace";

type Message = { role: "you" | "arcana"; text: string };
type Conversation = { id: number; title: string; folder?: string; preview?: string; updated_at?: string };
type Memory = { id: number; text: string; source?: string; created_at?: string };
type Settings = {
  accent: string; voice_profile: string; voice_style: string;
  response_style: string; voice_enabled: boolean;
  companion_position: "center" | "top-left" | "top-right" | "bottom-left" | "bottom-right";
};
const API = "http://127.0.0.1:8765";
const DEFAULT_SETTINGS: Settings = {
  accent: "#a78bfa", voice_profile: "en-GB-RyanNeural", voice_style: "Natural",
  response_style: "Balanced", voice_enabled: true, companion_position: "center"
};
const TABS = [
  { id: "Chat", icon: MessageCircle, label: "Chat" },
  { id: "Music", icon: Music2, label: "Resona" },
  { id: "History", icon: Clock3, label: "History" },
  { id: "Search", icon: Search, label: "Search" },
  { id: "Memory", icon: Bot, label: "Memory" },
  { id: "AI", icon: BrainCircuit, label: "AI" },
  { id: "Voice", icon: AudioLines, label: "Voice" },
  { id: "Appearance", icon: Palette, label: "Customize" },
  { id: "News", icon: Newspaper, label: "News" },
  { id: "Tasks", icon: CalendarCheck, label: "Tasks" },
  { id: "Utilities", icon: LayoutGrid, label: "Utilities" },
  { id: "Desktop", icon: Monitor, label: "Desktop" },
  { id: "Remote", icon: Smartphone, label: "Remote" },
  { id: "Integrations", icon: AppWindow, label: "Apps" },
];

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [memories, setMemories] = useState<Memory[]>([]);
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [voiceInfo, setVoiceInfo] = useState<any>(null);
  const [status, setStatus] = useState("Connecting…");
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const speechAudioRef = useRef<HTMLAudioElement | null>(null);
  const [draft, setDraft] = useState("");
  const [historyQuery, setHistoryQuery] = useState("");
  const [aiModel, setAiModel] = useState("gemini-3.5-flash-lite");
  const [aiFallbacks, setAiFallbacks] = useState("gemini-2.5-flash");
  const [aiRoutingMode, setAiRoutingMode] = useState("auto");
  const [aiConfigStatus, setAiConfigStatus] = useState("");
  const [wakeWordEnabled, setWakeWordEnabled] = useState(false);
  const [activeTab, setActiveTab] = useState("Chat");
  const [resonaQuery, setResonaQuery] = useState("");
  const [resonaStatus, setResonaStatus] = useState("Connecting to Resona…");
  const [resonaTrack, setResonaTrack] = useState<{title:string;artist?:string;thumbnail?:string;playing?:boolean}|null>(null);
  const resonaFrame = useRef<HTMLIFrameElement>(null);
  const [hoveredTab, setHoveredTab] = useState<number | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const messagesEnd = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<any>(null);
  const wakeRecognitionRef = useRef<any>(null);
  const wakeArmedRef = useRef(false);
  const wakeEnabledRef = useRef(false);
  const wakeCommandRef = useRef("");

  async function loadConversations() {
    try {
      const response = await fetch(`${API}/conversations`);
      if (response.ok) setConversations(await response.json());
    } catch { setStatus("Arcana service unavailable"); }
  }

  async function loadConversation(id: number) {
    const response = await fetch(`${API}/conversations/${id}/messages`);
    if (!response.ok) throw new Error("Couldn't load this conversation.");
    const rows = await response.json();
    setConversationId(id);
    setMessages(rows.map((m: any) => ({
      role: m.role === "user" ? "you" : "arcana", text: m.text
    })));
    setActiveTab("Chat");
  }

  async function createConversation() {
    try {
      const response = await fetch(`${API}/conversations`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ title: "New chat" })
      });
      if (!response.ok) throw new Error("Couldn't create a new chat.");
      const data = await response.json();
      setConversationId(data.id);
      setMessages([]);
      setDraft("");
      setActiveTab("Chat");
      await loadConversations();
    } catch (error) { setStatus(String(error)); }
  }

  useEffect(() => {
    let cancelled = false;
    async function connect() {
      for (let attempt = 0; attempt < 24 && !cancelled; attempt++) {
        try {
          const healthResponse = await fetch(`${API}/health`, { cache: "no-store" });
          if (!healthResponse.ok) throw new Error("Service is starting");
          const health = await healthResponse.json();
          const [settingsResponse, voicesResponse] = await Promise.all([
            fetch(`${API}/settings`), fetch(`${API}/voices`)
          ]);
          if (cancelled) return;
          if (settingsResponse.ok) {
            const loaded = await settingsResponse.json();
            const normalized = {
              ...DEFAULT_SETTINGS, ...loaded,
              voice_profile: loaded.voice_profile === "British Male" || loaded.voice_profile === "Russian Male"
                ? DEFAULT_SETTINGS.voice_profile
                : (loaded.voice_profile || DEFAULT_SETTINGS.voice_profile),
              companion_position: loaded.companion_position || "center"
            };
            setSettings(normalized);
          }
          if (voicesResponse.ok) setVoiceInfo(await voicesResponse.json());
          setStatus(health.ready ? "Arcana ready" : health.message);
          const created = await fetch(`${API}/conversations`, {
            method: "POST", headers: { "content-type": "application/json" },
            body: JSON.stringify({ title: "New chat" })
          });
          if (created.ok) {
            const data = await created.json();
            if (!cancelled) setConversationId(data.id);
          }
          await loadConversations();
          return;
        } catch {
          setStatus("Starting Arcana service…");
          await new Promise(resolve => setTimeout(resolve, 350));
        }
      }
      if (!cancelled) setStatus("Arcana service couldn't start. Check the service log.");
    }
    void connect();
    return () => { cancelled = true; wakeEnabledRef.current = false; recognitionRef.current?.stop?.(); wakeRecognitionRef.current?.stop?.(); };
  }, []);

  useEffect(() => {
    messagesEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  useEffect(() => {
    function onResonaMessage(event: MessageEvent) {
      if (event.origin !== "https://resonalive.vercel.app" || event.source !== resonaFrame.current?.contentWindow) return;
      const data = event.data;
      if (!data || typeof data !== "object" || typeof data.type !== "string") return;
      if (data.type === "resona:ready") setResonaStatus("Resona connected");
      if (data.type === "resona:status" && typeof data.message === "string") setResonaStatus(data.message);
      if (data.type === "resona:track" && data.track && typeof data.track.title === "string") setResonaTrack({ title: data.track.title, artist: String(data.track.artist || ""), thumbnail: String(data.track.thumbnail || ""), playing: !!data.playing });
      if (data.type === "resona:playing" && typeof data.playing === "boolean") setResonaTrack(current => current ? { ...current, playing: data.playing } : current);
    }
    window.addEventListener("message", onResonaMessage);
    return () => window.removeEventListener("message", onResonaMessage);
  }, []);

  function sendResonaCommand(command: string, payload: Record<string, unknown> = {}) {
    const target = resonaFrame.current?.contentWindow;
    if (!target) { setResonaStatus("Resona is still loading"); return; }
    target.postMessage({ type: "arcana:command", command, ...payload }, "https://resonalive.vercel.app");
  }

  function searchResona() {
    const query = resonaQuery.trim();
    if (query.length < 3) { setResonaStatus("Enter at least 3 characters to search"); return; }
    sendResonaCommand("search", { query });
    setResonaStatus(`Searching Resona for “${query}”…`);
  }

  async function send(overrideText?: string) {
    const value = (overrideText ?? draft).trim();
    if (!value || busy || conversationId === null) return;
    const musicSearch = value.match(/^(?:arcana[, ]*)?(?:search|find) (?:for )?(?:music|a song|the song)?\s*(?:for )?(.+)$/i);
    const playSpecific = value.match(/^(?:arcana[, ]*)?play (?:the song )?(.+)$/i);
    const musicAction = /^(?:arcana[, ]*)?(?:pause|stop) (?:the )?(?:music|song|resona)$/i.test(value) ? "pause"
      : /^(?:arcana[, ]*)?(?:play|resume) (?:the )?(?:music|song|resona)$/i.test(value) ? "play"
      : /^(?:arcana[, ]*)?(?:next|skip)(?: song| track)?$/i.test(value) ? "next"
      : /^(?:arcana[, ]*)?(?:previous|back)(?: song| track)?$/i.test(value) ? "previous" : "";
    if (musicSearch?.[1]) {
      const query = musicSearch[1].trim();
      const reply = `Searching Resona for “${query}”.`;
      setMessages(current => [...current, { role: "you", text: value }, { role: "arcana", text: reply }]);
      if (settings.voice_enabled) void speakReply(reply);
      setDraft(""); setActiveTab("Music"); sendResonaCommand("search", { query }); return;
    }
    if (playSpecific?.[1] && !/^(music|song|resona)$/i.test(playSpecific[1].trim())) {
      const query = playSpecific[1].trim();
      const reply = `Finding “${query}” in Resona and starting the closest match.`;
      setMessages(current => [...current, { role: "you", text: value }, { role: "arcana", text: reply }]);
      if (settings.voice_enabled) void speakReply(reply);
      setDraft(""); setActiveTab("Music"); sendResonaCommand("play-search", { query }); return;
    }
    if (musicAction) {
      const labels: Record<string,string> = { pause: "Pausing Resona.", play: "Resuming Resona.", next: "Skipping to the next track.", previous: "Going to the previous track." };
      setMessages(current => [...current, { role: "you", text: value }, { role: "arcana", text: labels[musicAction] }]);
      if (settings.voice_enabled) void speakReply(labels[musicAction]);
      setDraft(""); setActiveTab("Music"); sendResonaCommand(musicAction); return;
    }
    setMessages(current => [...current, { role: "you", text: value }]);
    setDraft("");
    setBusy(true);
    try {
      const response = await fetch(`${API}/chat`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ text: value, conversation_id: conversationId })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Request failed");
      setMessages(current => [...current, { role: "arcana", text: data.reply }]);
      if (settings.voice_enabled && data.reply) void speakReply(data.reply);
      await loadConversations();
    } catch (error) {
      setMessages(current => [...current, { role: "arcana", text: `Could not reach Arcana service: ${String(error)}` }]);
    } finally { setBusy(false); }
  }

  async function listenOffline() {
    try {
      const response = await fetch(`${API}/listen`, { method: "POST" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Microphone unavailable.");
      setDraft(data.text);
      setStatus("Voice captured");
    } catch (error) { setStatus(String(error)); }
    finally { setListening(false); }
  }

  function startListening() {
    if (listening) {
      recognitionRef.current?.stop?.();
      setListening(false);
      return;
    }
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setListening(true);
      void listenOffline();
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.lang = settings.voice_profile === "Russian Male" ? "ru-RU" : "en-GB";
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.onstart = () => { setListening(true); setStatus("Listening…"); };
    recognition.onresult = (event: any) => {
      let transcript = "";
      for (let i = event.resultIndex; i < event.results.length; i++) transcript += event.results[i][0].transcript;
      setDraft(transcript);
    };
    recognition.onerror = (event: any) => {
      const error = event.error || "recognition failed";
      if (error !== "not-allowed") {
        setStatus("Browser speech recognition unavailable; trying offline microphone…");
        setListening(true);
        void listenOffline();
      } else {
        setStatus("Microphone permission was denied. Allow microphone access for Arcana in Windows settings.");
        setListening(false);
      }
    };
    recognition.onend = () => { setListening(false); setStatus("Ready"); };
    recognitionRef.current = recognition;
    try { recognition.start(); }
    catch { setListening(false); void listenOffline(); }
  }

  function toggleWakeWord() {
    if (wakeWordEnabled) {
      wakeEnabledRef.current = false;
      wakeRecognitionRef.current?.stop?.();
      wakeRecognitionRef.current = null;
      wakeArmedRef.current = false;
      wakeCommandRef.current = "";
      setWakeWordEnabled(false);
      setStatus("Wake word listening stopped");
      return;
    }
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setStatus("Wake word requires Windows WebView speech recognition. This device only exposes one-shot microphone input.");
      return;
    }
    const recognition = new SpeechRecognition();
    wakeEnabledRef.current = true;
    recognition.lang = settings.voice_profile === "Russian Male" ? "ru-RU" : "en-GB";
    recognition.continuous = true;
    recognition.interimResults = false;
    wakeArmedRef.current = false;
    wakeCommandRef.current = "";
    recognition.onstart = () => { setWakeWordEnabled(true); setStatus('Listening for "Arcana"…'); };
    recognition.onresult = (event: any) => {
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = String(event.results[i][0]?.transcript || "").trim();
        if (!transcript) continue;
        if (!wakeArmedRef.current) {
          const match = transcript.match(/\barcana\b[,:]?\s*(.*)/i);
          if (!match) continue;
          wakeArmedRef.current = true;
          const rest = (match[1] || "").trim();
          if (rest) {
            wakeCommandRef.current = rest;
            setDraft(rest);
            recognition.stop();
          } else {
            setStatus("Wake word detected. Say your request now.");
          }
        } else {
          wakeCommandRef.current = transcript;
          setDraft(transcript);
          recognition.stop();
        }
      }
    };
    recognition.onerror = (event: any) => {
      wakeEnabledRef.current = false;
      setWakeWordEnabled(false);
      setStatus("Wake-word microphone error: " + (event.error || "unknown error"));
    };
    recognition.onend = () => {
      const command = wakeCommandRef.current.trim();
      wakeRecognitionRef.current = null;
      wakeCommandRef.current = "";
      if (command) {
        wakeArmedRef.current = false;
        wakeEnabledRef.current = false;
        setWakeWordEnabled(false);
        setActiveTab("Chat");
        setStatus("Wake word heard — sending request");
        window.setTimeout(() => void send(command), 120);
      } else if (wakeEnabledRef.current) {
        window.setTimeout(() => {
          if (!wakeEnabledRef.current) return;
          try { recognition.start(); }
          catch { wakeEnabledRef.current = false; setWakeWordEnabled(false); setStatus("Wake-word listening stopped by the speech service."); }
        }, 400);
      } else {
        setWakeWordEnabled(false);
        setStatus("Wake word listening stopped");
      }
    };
    wakeRecognitionRef.current = recognition;
    try { recognition.start(); }
    catch (error) { wakeEnabledRef.current = false; setWakeWordEnabled(false); setStatus("Could not start wake-word listening: " + String(error)); }
  }

  async function saveSettings(next = settings) {
    try {
      const response = await fetch(`${API}/settings`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify(next)
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Settings could not be saved.");
      setSettings(data);
      setStatus("Settings saved");
    } catch (error) { setStatus(String(error)); }
  }

  async function refreshMemories() {
    try {
      const response = await fetch(`${API}/memories`);
      if (response.ok) setMemories(await response.json());
    } catch (error) { setStatus(String(error)); }
  }

  async function renameConversation(item: Conversation) {
    const title = window.prompt("Rename conversation", item.title || "New chat");
    if (title === null || !title.trim()) return;
    try {
      const response = await fetch(`${API}/conversations/${item.id}`, {
        method: "PATCH", headers: { "content-type": "application/json" },
        body: JSON.stringify({ title: title.trim() })
      });
      if (!response.ok) throw new Error("Couldn't rename conversation.");
      await loadConversations();
    } catch (error) { setStatus(String(error)); }
  }

  async function moveConversation(item: Conversation) {
    const folder = window.prompt("Move conversation to folder", item.folder || "General");
    if (folder === null || !folder.trim()) return;
    try {
      const response = await fetch(`${API}/conversations/${item.id}`, {
        method: "PATCH", headers: { "content-type": "application/json" },
        body: JSON.stringify({ folder: folder.trim() })
      });
      if (!response.ok) throw new Error("Couldn't move conversation.");
      await loadConversations();
    } catch (error) { setStatus(String(error)); }
  }

  async function editMemory(memory: Memory) {
    const content = window.prompt("Edit saved memory", memory.text);
    if (content === null || !content.trim()) return;
    try {
      const response = await fetch(`${API}/memories/${memory.id}`, {
        method: "PATCH", headers: { "content-type": "application/json" },
        body: JSON.stringify({ content: content.trim() })
      });
      if (!response.ok) throw new Error("Couldn't update memory.");
      await refreshMemories();
    } catch (error) { setStatus(String(error)); }
  }

  async function deleteMemory(id: number) {
    if (!window.confirm("Delete this saved memory?")) return;
    try {
      const response = await fetch(`${API}/memories/${id}`, { method: "DELETE" });
      if (!response.ok) throw new Error("Couldn't delete memory.");
      await refreshMemories();
    } catch (error) { setStatus(String(error)); }
  }

  async function loadAiConfig() {
    setAiConfigStatus("Loading model settings…");
    try {
      const response = await fetch(API + "/ai/models");
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "AI settings unavailable");
      setAiModel(data.selected || "gemini-3.5-flash-lite");
      setAiFallbacks((data.fallback_models || []).join(", "));
      setAiRoutingMode(data.routing_mode || "auto");
      setAiConfigStatus("Connected to " + (data.provider || "AI provider"));
    } catch (error) { setAiConfigStatus(String(error)); }
  }

  async function saveAiConfig() {
    setAiConfigStatus("Saving model settings…");
    try {
      const response = await fetch(API + "/ai/model", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ model: aiModel.trim(), fallback_models: aiFallbacks.split(",").map(v => v.trim()).filter(Boolean), routing_mode: aiRoutingMode })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not save AI settings");
      setAiConfigStatus("Saved. Primary: " + data.selected + "; fallback models: " + data.fallback_models.length);
    } catch (error) { setAiConfigStatus(String(error)); }
  }

  async function deleteConversation(id: number) {
    try {
      const response = await fetch(`${API}/conversations/${id}`, { method: "DELETE" });
      if (!response.ok) throw new Error("Couldn't delete conversation.");
      if (conversationId === id) await createConversation();
      await loadConversations();
    } catch (error) { setStatus(String(error)); }
  }

  async function speakReply(text: string) {
    const cleanText = text.trim();
    if (!cleanText) return;
    speechAudioRef.current?.pause();
    speechAudioRef.current = null;
    window.speechSynthesis?.cancel();
    setSpeaking(true);
    try {
      const response = await fetch(`${API}/speak`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ text: cleanText.slice(0, 7000), voice_profile: settings.voice_profile, voice_style: settings.voice_style })
      });
      if (!response.ok) throw new Error("Online voice unavailable");
      const audioUrl = URL.createObjectURL(await response.blob());
      const audio = new Audio(audioUrl);
      speechAudioRef.current = audio;
      audio.onended = () => { setSpeaking(false); URL.revokeObjectURL(audioUrl); if (speechAudioRef.current === audio) speechAudioRef.current = null; };
      audio.onerror = () => { setSpeaking(false); URL.revokeObjectURL(audioUrl); if (speechAudioRef.current === audio) speechAudioRef.current = null; };
      await audio.play();
    } catch {
      const utterance = new SpeechSynthesisUtterance(cleanText);
      const voices = window.speechSynthesis?.getVoices?.() || [];
      const language = settings.voice_profile.slice(0, 5).toLowerCase();
      const localVoice = voices.find(voice => voice.lang.toLowerCase().startsWith(language))
        || voices.find(voice => voice.lang.toLowerCase().startsWith("en"));
      if (localVoice) utterance.voice = localVoice;
      utterance.rate = settings.voice_style === "Warm & relaxed" ? 0.92 : settings.voice_style === "Bright & expressive" ? 1.06 : 1;
      utterance.onstart = () => setSpeaking(true);
      utterance.onend = () => setSpeaking(false);
      utterance.onerror = () => setSpeaking(false);
      window.speechSynthesis?.speak(utterance);
    }
  }

  async function testVoice() {
    await saveSettings();
    void speakReply("Hello. I am Arcana. Your desktop assistant is ready.");
  }

  function setPreference<K extends keyof Settings>(key: K, value: Settings[K]) {
    setSettings(current => ({ ...current, [key]: value }));
  }

  return (
    <main className="app" style={{ "--accent": settings.accent } as React.CSSProperties}>
      <aside className={`sidebar ${sidebarOpen ? "open" : "closed"}`}>
        <div className="side-brand">
          <div className="brand-icon"><Sparkles size={20}/></div>
          {sidebarOpen && <span>Arcana</span>}
          <button className="icon-button side-toggle" onClick={() => setSidebarOpen(value => !value)} title="Toggle sidebar"><ChevronDown size={16}/></button>
        </div>
        <button className="new-chat" onClick={createConversation}>
          <Plus size={17}/>{sidebarOpen && <span>New chat</span>}
        </button>
        {sidebarOpen && <>
          <div className="side-label">RECENT</div>
          <div className="side-history">
            {conversations.slice(0, 30).map(item => (
              <button key={item.id} className={`history-link ${conversationId === item.id ? "selected" : ""}`}
                onClick={() => void loadConversation(item.id)} title={item.title}>
                <MessageCircle size={15}/><span>{item.title || "New chat"}</span>
              </button>
            ))}
            {conversations.length === 0 && <p className="side-empty">Your chats will appear here.</p>}
          </div>
          <button className="side-settings" onClick={() => setActiveTab("Appearance")}><Settings2 size={16}/> Settings</button>
        </>}
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="top-brand">
            <button className="icon-button mobile-menu" onClick={() => setSidebarOpen(value => !value)} title="Toggle sidebar"><Waves size={18}/></button>
            <div className="wordmark">Arcana</div>
            <span className="status-pill"><i/> {status}</span>
          </div>
          <nav className="dock" onMouseLeave={() => setHoveredTab(null)} aria-label="Main navigation">
            {TABS.map((tab, index) => {
              const Icon = tab.icon;
              const distance = hoveredTab === null ? 0 : Math.abs(hoveredTab - index);
              const scale = hoveredTab === null ? 1 : distance === 0 ? 1.28 : distance === 1 ? 1.12 : 1;
              return (
                <button key={tab.id} className={`dock-item ${activeTab === tab.id ? "active" : ""}`}
                  style={{ transform: `translateY(${scale > 1 ? -3 : 0}px) scale(${scale})` }}
                  onMouseEnter={() => setHoveredTab(index)} onFocus={() => setHoveredTab(index)}
                  onClick={() => { setActiveTab(tab.id); if (tab.id === "Memory") void refreshMemories(); if (tab.id === "AI") void loadAiConfig(); }}
                  title={tab.label} aria-label={tab.label}>
                  <Icon size={19}/><span>{tab.label}</span>
                </button>
              );
            })}
          </nav>
          <div className="top-actions">
            <button className="icon-button" title={settings.voice_enabled ? "Mute spoken replies" : "Enable spoken replies"}
              onClick={() => { const next = { ...settings, voice_enabled: !settings.voice_enabled }; setSettings(next); void saveSettings(next); }}>
              {settings.voice_enabled ? <Volume2 size={18}/> : <VolumeX size={18}/>}
            </button>
          </div>
        </header>

        <div className={`arcana-companion companion-${settings.companion_position}`} aria-live="polite" aria-label="Arcana animated companion">
          <div className="companion-face"><ArcanaPixelFace mood={speaking ? "speaking" : listening ? "listening" : busy ? "thinking" : "idle"} size={68}/></div>
          <span className="companion-name">ARCANA</span>
          {(speaking || listening || busy) && <span className="companion-caption">{speaking ? "Speaking…" : listening ? "Listening…" : "Thinking…"}</span>}
        </div>

        {activeTab === "Chat" && <section className="chat-screen">
          <div className="chat-scroll">
            {messages.length === 0 ? (
              <div className="welcome">
                <div className="welcome-mark pixel-welcome"><ArcanaPixelFace mood="idle" size={76}/></div>
                <h1>What can I help with?</h1>
                <p>Ask anything. Arcana is ready.</p>
              </div>
            ) : (
              <div className="message-list">
                {messages.map((message, index) => (
                  <article className={`message-row ${message.role}`} key={index}>
                    {message.role === "arcana" && <div className="assistant-avatar pixel-avatar"><ArcanaPixelFace mood={listening ? "listening" : busy ? "thinking" : "idle"} size={30}/></div>}
                    <div className="message-bubble">
                      <div className="message-author">{message.role === "you" ? "You" : "Arcana"}</div>
                      <p>{message.text}</p>
                    </div>
                  </article>
                ))}
                {busy && <div className="thinking"><span/><span/><span/> Arcana is thinking</div>}
                <div ref={messagesEnd}/>
              </div>
            )}
          </div>
          <div className="composer-wrap">
            <div className="composer">
              <textarea value={draft} onChange={event => setDraft(event.target.value)}
                onKeyDown={event => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void send(); } }}
                placeholder="Message Arcana…" rows={1} aria-label="Message Arcana"/>
              <div className="composer-actions">
                <span className="composer-hint">Enter to send · Shift + Enter for a new line</span>
                <button className={`mic-button ${listening ? "listening" : ""}`} onClick={startListening}
                  title={listening ? "Stop listening" : "Start voice input"}>{listening ? <MicOff size={18}/> : <Mic size={18}/>}</button>
                <button className="send-button" onClick={() => void send()} disabled={busy || !draft.trim()}>
                  <Send size={17}/>
                </button>
              </div>
            </div>
            <p className="privacy-note">Arcana can make mistakes. Check important information.</p>
          </div>
        </section>}

        {activeTab === "History" && <section className="content-page">
          <div className="page-title"><div><span className="eyebrow">YOUR WORKSPACE</span><h1>Conversation history</h1><p>Pick up where you left off.</p></div><button className="primary-button" onClick={createConversation}><Plus size={16}/> New chat</button></div>
          <input className="history-search" value={historyQuery} onChange={e => setHistoryQuery(e.target.value)} placeholder="Search conversations by title or preview…"/>
          <div className="conversation-grid">
            {conversations.filter(item => (item.title + " " + (item.preview || "") + " " + (item.folder || "")).toLowerCase().includes(historyQuery.toLowerCase())).map(item => (
              <article className="conversation-card" key={item.id}>
                <button className="conversation-open" onClick={() => void loadConversation(item.id)}>
                  <MessageCircle size={17}/><strong>{item.title || "New chat"}</strong>
                  <span>{item.preview || "No messages yet"}</span>
                  <small>{item.folder || "General"} · {item.updated_at || ""}</small>
                </button>
                <div className="history-card-actions"><button onClick={() => void renameConversation(item)} title="Rename conversation"><Pencil size={13}/></button><button onClick={() => void moveConversation(item)} title="Move to folder"><Folder size={13}/></button><button onClick={() => void deleteConversation(item.id)} title="Delete conversation"><Trash2 size={13}/></button></div>
              </article>
            ))}
            {conversations.length === 0 && <div className="empty-state">No conversations yet. Start a new chat.</div>}
          </div>
        </section>}

        {activeTab === "Memory" && <section className="content-page">
          <div className="page-title"><div><span className="eyebrow">LOCAL KNOWLEDGE</span><h1>Memory</h1><p>Long-term notes saved by Arcana on this device.</p></div><button className="secondary-button" onClick={() => void refreshMemories()}>Refresh</button></div>
          <div className="memory-grid">
            {memories.map(memory => <article className="memory-card" key={memory.id}><span>MEMORY #{memory.id} · {memory.source || "saved"}</span><p>{memory.text}</p><div className="memory-actions"><button onClick={() => void editMemory(memory)}>Edit</button><button onClick={() => void deleteMemory(memory.id)}>Delete</button></div></article>)}
            {memories.length === 0 && <div className="empty-state">No saved memories yet.</div>}
          </div>
        </section>}

        {activeTab === "AI" && <section className="content-page">
          <div className="page-title"><div><span className="eyebrow">MODEL CONTROL</span><h1>AI intelligence</h1><p>Choose the Gemini model Arcana uses and configure automatic fallback.</p></div><button className="secondary-button" onClick={() => void loadAiConfig()}>Refresh</button></div>
          <div className="settings-card ai-config">
            <label>Primary Gemini model<input value={aiModel} onChange={event => setAiModel(event.target.value)} placeholder="Model ID from Google AI Studio"/></label>
            <label>Fallback models, in order<input value={aiFallbacks} onChange={event => setAiFallbacks(event.target.value)} placeholder="model-id-1, model-id-2"/></label>
            <label>Routing mode<select value={aiRoutingMode} onChange={event => setAiRoutingMode(event.target.value)}><option value="auto">Automatic — choose based on request complexity</option><option value="primary">Primary model first, then fallbacks</option></select></label>
            <div className="inline-actions"><button className="primary-button" onClick={() => void saveAiConfig()}><Check size={15}/> Save AI settings</button></div>
            <p className="ai-config-note">{aiConfigStatus || "Use model IDs available to your Google AI Studio account. Arcana will try configured fallback models if the selected model fails."} Model availability, quotas and regional access are controlled by Google.</p>
          </div>
        </section>}

        {activeTab === "Voice" && <section className="content-page">
          <div className="page-title"><div><span className="eyebrow">SPEECH & LISTENING</span><h1>Voice</h1><p>Choose how Arcana sounds and how you speak to it.</p></div></div>
          <div className="settings-card voice-card">
            <div className="voice-preview-icon"><AudioLines size={25}/></div>
            <div className="voice-fields">
              <label>Voice profile
                <select value={settings.voice_profile} onChange={event => setPreference("voice_profile", event.target.value)}>
                  <option value="en-GB-RyanNeural">Ryan · British male</option>
                  <option value="en-GB-ThomasNeural">Thomas · British male</option>
                  <option value="en-GB-SoniaNeural">Sonia · British female</option>
                  <option value="en-IN-PrabhatNeural">Prabhat · Indian male</option>
                  <option value="en-IN-NeerjaNeural">Neerja · Indian female</option>
                  <option value="en-US-GuyNeural">Guy · American male</option>
                  <option value="en-US-JennyNeural">Jenny · American female</option>
                </select>
              </label>
              <label>Speaking style
                <select value={settings.voice_style} onChange={event => setPreference("voice_style", event.target.value)}>
                  <option>Natural</option><option>Warm & relaxed</option><option>Bright & expressive</option>
                </select>
              </label>
              <div className="voice-availability">
                <Check size={15}/> {voiceInfo?.engine || "Microsoft Edge neural voices"} · Online, no API key required. Windows speech is the offline fallback.
              </div>
              <div className="inline-actions"><button className="primary-button" onClick={() => void saveSettings()}><Check size={16}/> Save voice</button><button className="secondary-button" onClick={() => void testVoice()}><AudioLines size={16}/> Test voice</button></div>
            </div>
          </div>
          <div className="settings-card voice-toggle">
            <div><strong>Spoken AI replies</strong><p>Arcana speaks replies with your selected neural voice. If the online voice is unavailable, Windows speech is used instead.</p></div>
            <button className={`switch ${settings.voice_enabled ? "on" : ""}`} onClick={() => { const next = { ...settings, voice_enabled: !settings.voice_enabled }; setSettings(next); void saveSettings(next); }} aria-label="Toggle spoken replies"><span/></button>
          </div>
          <div className="settings-card voice-toggle">
            <div><strong>Microphone input</strong><p>Use your microphone to dictate a message. Recognition uses the selected language when supported.</p></div>
            <button className="secondary-button" onClick={startListening} disabled={listening}>{listening ? "Listening…" : "Try microphone"}</button>
          </div>
          <div className="settings-card voice-toggle">
            <div><strong>Wake word: "Arcana"</strong><p>Keep speech recognition listening while this option is enabled. Say "Arcana" followed by your request. Requires WebView speech recognition and an open Arcana window.</p></div>
            <button className={`switch ${wakeWordEnabled ? "on" : ""}`} onClick={toggleWakeWord} aria-label="Toggle wake word"><span/></button>
          </div>
        </section>}

        {activeTab === "Appearance" && <section className="content-page">
          <div className="page-title"><div><span className="eyebrow">MAKE IT YOURS</span><h1>Customize</h1><p>Personalize Arcana's look, background and companion position.</p></div></div>
          <div className="settings-card appearance-card">
            <div><strong>Accent colour</strong><p>Buttons, highlights, active tabs and interface glow.</p></div>
            <input type="color" value={settings.accent} onChange={event => setPreference("accent", event.target.value)} aria-label="Accent colour"/>
          </div>
          <div className="settings-card companion-position-card">
            <div><strong>Pixel companion position</strong><p>Choose where Arcana's animated face appears on your screen. Center is the default.</p></div>
            <select value={settings.companion_position} onChange={event => setPreference("companion_position", event.target.value as Settings["companion_position"])}>
              <option value="center">Center</option><option value="top-left">Top left</option><option value="top-right">Top right</option><option value="bottom-left">Bottom left</option><option value="bottom-right">Bottom right</option>
            </select>
          </div>
          <div className="palette-row">
            {["#a78bfa", "#60a5fa", "#2dd4bf", "#f59e0b", "#f472b6", "#e5e7eb"].map(color =>
              <button key={color} className={`swatch ${settings.accent === color ? "chosen" : ""}`}
                style={{ background: color }} onClick={() => setPreference("accent", color)} title={color}/>)}
          </div>
          <div className="settings-card appearance-card">
            <div><strong>Save appearance</strong><p>Your colour preference is stored locally.</p></div>
            <button className="primary-button" onClick={() => void saveSettings()}><Check size={16}/> Save changes</button>
          </div>
        </section>}
        {activeTab === "Music" && <section className="content-page resona-page">
          <div className="page-title resona-heading"><div><span className="eyebrow">ARCANA × RESONA</span><h1>Music</h1><p>Search, listen and control Resona without leaving Arcana.</p></div><ArcanaPixelFace mood={resonaTrack?.playing ? "speaking" : "idle"} size={54}/></div>
          <div className="resona-control-card">
            <form className="resona-search" onSubmit={event => { event.preventDefault(); searchResona(); }}>
              <input value={resonaQuery} onChange={event => setResonaQuery(event.target.value)} placeholder="Search songs, artists or albums…" aria-label="Search Resona"/>
              <button className="primary-button" type="submit"><Search size={16}/> Search</button>
            </form>
            <div className="resona-now-playing">
              {resonaTrack?.thumbnail ? <img src={resonaTrack.thumbnail} alt="" /> : <div className="resona-art-placeholder"><Music2 size={22}/></div>}
              <div className="resona-track-copy"><span className="eyebrow">NOW PLAYING</span><strong>{resonaTrack?.title || "Nothing playing yet"}</strong><small>{resonaTrack?.artist || "Choose a track in Resona"}</small></div>
              <div className="resona-transport">
                <button className="secondary-button" onClick={() => sendResonaCommand("previous")} aria-label="Previous track"><ChevronDown className="resona-prev-icon" size={17}/></button>
                <button className="primary-button" onClick={() => sendResonaCommand("toggle")} aria-label={resonaTrack?.playing ? "Pause" : "Play"}>{resonaTrack?.playing ? <VolumeX size={17}/> : <Volume2 size={17}/>}</button>
                <button className="secondary-button" onClick={() => sendResonaCommand("next")} aria-label="Next track"><ChevronDown className="resona-next-icon" size={17}/></button>
              </div>
            </div>
            <div className="resona-status"><span className="resona-status-dot"/>{resonaStatus}<a href="https://resonalive.vercel.app/" target="_blank" rel="noreferrer">Open full Resona ↗</a></div>
          </div>
          <div className="resona-embed-shell"><iframe ref={resonaFrame} title="Resona music player" src="https://resonalive.vercel.app/" allow="autoplay; encrypted-media; picture-in-picture" onLoad={() => { setResonaStatus("Resona loaded — connecting controls…"); resonaFrame.current?.contentWindow?.postMessage({type:"arcana:hello"}, "https://resonalive.vercel.app"); }}/></div>
          <p className="workspace-note">Arcana controls Resona through a restricted cross-app bridge. Your Resona account, playlists and listening history stay in Resona.</p>
        </section>}
        {activeTab === "Appearance" && <Workspace tab="Appearance"/>}
        {["News", "Tasks", "Utilities", "Desktop", "Remote", "Integrations"].includes(activeTab) && <Workspace tab={activeTab}/>}
      </section>
    </main>
  );
}
