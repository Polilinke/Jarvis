"""Arcana voice companion desktop UI with Gemini and local memory."""
from __future__ import annotations
import math, os, re, json, shutil, subprocess, threading, time, webbrowser, urllib.request, xml.etree.ElementTree as ET, ctypes
from datetime import datetime
import tkinter as tk
from tkinter import messagebox, simpledialog, colorchooser, ttk
import psutil
from dotenv import load_dotenv
from brain.assistant import Jarvis
from memory.store import MemoryStore
from providers.gemini import GeminiProvider
from providers.voice import listen_once, speak, listen_for_wake_word
from providers.live_voice import run_live_session

BG = "#10101b"; PANEL = "#202033"; EDGE = "#474767"; CYAN = "#9b8cff"
BRIGHT = "#f2edff"; DIM = "#aaa8c2"; FAINT = "#30304b"; WHITE = "#f7f5ff"
GREEN = "#80f0ce"; AMBER = "#ffc878"; SYSTEM_COLOR = "#ff8ec7"
ACCENT_DEFAULT = CYAN
FONT = ("Segoe UI", 10); BOLD = ("Segoe UI", 10, "bold"); SMALL = ("Segoe UI", 9)

class JarvisApp(tk.Tk):
    def __init__(self, assistant: Jarvis, store: MemoryStore):
        super().__init__(); self.assistant=assistant; self.store=store
        self.busy=False; self.listening=False; self.voice_enabled=True; self.live_active=False; self.live_stop_event=None; self.running=True; self.started=time.time(); self.rot=0
        self.news_items=[]; self.reminders=[]; self._reminder_ids=[]; self.anim_phase=0
        self.input_level=0.0; self.output_level=0.0; self.theme_accent=ACCENT_DEFAULT
        self.settings_path=os.path.join("data","arcana_settings.json"); self.settings_data={}
        try:
            with open(self.settings_path,"r",encoding="utf-8") as sf: self.settings_data=json.load(sf)
            self.theme_accent=self.settings_data.get("accent",ACCENT_DEFAULT)
            if not isinstance(self.theme_accent,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",self.theme_accent): self.theme_accent=ACCENT_DEFAULT
        except (OSError,ValueError,TypeError,AttributeError): self.settings_data={}
        self.voice_name=self.settings_data.get("voice_name",""); self.voice_rate=int(self.settings_data.get("voice_rate",0)); self.voice_volume=int(self.settings_data.get("voice_volume",100))
        self.response_style=self.settings_data.get("response_style","Balanced"); self.assistant.provider.response_style=self.response_style; self.show_nav=bool(self.settings_data.get("show_nav",True)); self.show_right=bool(self.settings_data.get("show_right",True))
        self.wake_enabled=bool(self.settings_data.get("wake_word",False)); self.wake_active=False; self.wake_stop_event=None; self.speaking=False
        self.system_audio_active=False; self.system_audio_stop_event=None; self.system_audio_thread=None; self.system_level=0.0
        saved_order=self.settings_data.get("dashboard_order",[])
        self.dashboard_order=saved_order if isinstance(saved_order,list) else []
        self.dashboard_cards=[]
        self._apply_accent(self.theme_accent, persist=False)
        self.is_fullscreen=False; self.windowed_geometry="1440x900"; self._anim_after_id=None
        self.title("Arcana | Voice Companion"); self.geometry(self.windowed_geometry); self.minsize(980,700); self.configure(bg=BG)
        try: self.attributes("-alpha",0.97)
        except tk.TclError: pass
        self.bind("<Configure>", self._responsive_layout)
        self.bind("<F11>", self._fullscreen_key); self.bind("<Escape>", self._escape_fullscreen); self.bind("<Alt-Return>", self._fullscreen_key)
        self.protocol("WM_DELETE_WINDOW", self.close)
        for c in range(12): self.grid_columnconfigure(c, weight=1, uniform="col")
        self.grid_rowconfigure(1, weight=1); self.grid_rowconfigure(2, weight=0)
        psutil.cpu_percent(None)
        self._build_top(); self._build_left(); self._build_centre(); self._build_right(); self._build_bottom()
        self._responsive_layout()
        self._fetch_news(); self.after(30000, self._refresh_news); self.after(1000, self._check_reminders)
        self._fetch_weather(); self.after(900000, self._weather_refresh_loop)
        self._log("ARCANA", "Online. Type /help for memory and assistant commands.", GREEN)
        self._tick(); self._animate()
        self.wake_button.configure(text="WAKE WORD ON" if self.wake_enabled else "WAKE WORD OFF",fg=GREEN if self.wake_enabled else BRIGHT)
        self.after(180,self._enable_glass_backdrop)
        if self.wake_enabled: self.after(1800,self._start_wake_word)

    def panel(self, parent, title, **grid):
        box=tk.Frame(parent,bg=PANEL,highlightthickness=1,highlightbackground=EDGE,bd=0)
        header=tk.Frame(box,bg=PANEL)
        header.pack(fill="x",padx=12,pady=(9,5))
        grip=tk.Label(header,text="⠿",bg=PANEL,fg=DIM,font=("Segoe UI Symbol",12),cursor="fleur")
        grip.pack(side="right")
        tk.Label(header,text=title,bg=PANEL,fg=CYAN,font=BOLD,anchor="w").pack(side="left",fill="x",expand=True)
        tk.Frame(box,bg=EDGE,height=1).pack(fill="x",padx=11)
        box._drag_handle=grip
        return box
    def _build_top(self):
        top=tk.Frame(self,bg=BG,height=64); top.grid(row=0,column=0,columnspan=3,sticky="ew",padx=18,pady=(12,7)); top.grid_propagate(False)
        brand=tk.Frame(top,bg=BG); brand.pack(side="left",fill="y")
        tk.Label(brand,text="✦",bg=BG,fg=CYAN,font=("Segoe UI Symbol",24,"bold")).pack(side="left",padx=(2,10))
        tk.Label(brand,text="ARCANA",bg=BG,fg=WHITE,font=("Segoe UI",19,"bold")).pack(side="left")
        tk.Label(brand,text="VOICE COMPANION",bg=BG,fg=DIM,font=SMALL).pack(side="left",padx=(12,4),pady=(14,0))
        self.topdate=tk.Label(top,text="",bg=BG,fg=DIM,font=FONT); self.topdate.pack(side="left",padx=(28,0))
        self.clock=tk.Label(top,text="",bg=BG,fg=WHITE,font=BOLD); self.clock.pack(side="left",padx=(16,0))
        self.date=tk.Label(top,text="",bg=BG,fg=DIM,font=SMALL); self.date.pack(side="left",padx=(8,0))
        controls=tk.Frame(top,bg=BG); controls.pack(side="right",fill="y")
        self.topstatus=tk.Label(controls,text="●  READY",bg=BG,fg=GREEN,font=BOLD); self.topstatus.pack(side="right",padx=(14,4),pady=15)
        self.fullscreen_btn=tk.Button(controls,text="⛶",command=self.toggle_fullscreen,bg=PANEL,fg=BRIGHT,activebackground=FAINT,activeforeground=WHITE,relief="flat",font=("Segoe UI Symbol",15),width=3,pady=5,cursor="hand2")
        self.fullscreen_btn.pack(side="right",padx=4,pady=7); self._add_bounce(self.fullscreen_btn)
        tk.Button(controls,text="✦  COLORS",command=self._choose_accent,bg=PANEL,fg=CYAN,activebackground=FAINT,activeforeground=WHITE,relief="flat",font=BOLD,padx=14,pady=9,cursor="hand2").pack(side="right",padx=4,pady=7)
        tk.Frame(self,bg=EDGE,height=1).grid(row=0,column=0,columnspan=3,sticky="sew",padx=20)
    def _fullscreen_key(self, event=None):
        self.toggle_fullscreen()
        return "break"

    def _escape_fullscreen(self, event=None):
        if self.is_fullscreen:
            self.toggle_fullscreen(force_off=True)
            return "break"

    def toggle_fullscreen(self, force_off=False):
        """Toggle borderless fullscreen without changing the saved project files."""
        if not self.is_fullscreen:
            self.windowed_geometry = self.geometry()
            self.is_fullscreen = True
            self.attributes("-fullscreen", True)
            self.fullscreen_btn.configure(text="▣  WINDOWED [ESC]")
            self._log("SYSTEM", "Fullscreen HUD enabled. Press F11 or Escape to exit.")
        elif force_off or self.is_fullscreen:
            self.is_fullscreen = False
            self.attributes("-fullscreen", False)
            self.geometry(self.windowed_geometry or "1440x900")
            self.fullscreen_btn.configure(text="⛶  FULLSCREEN [F11]")
            if not force_off:
                self._log("SYSTEM", "Returned to windowed HUD.")

    def _build_left(self):
        rail=tk.Frame(self,bg=BG,width=78); self.nav_frame=rail; rail.grid(row=1,column=0,sticky="nsw",padx=(14,4),pady=12); rail.grid_propagate(False)
        mark=tk.Label(rail,text="✦",bg=PANEL,fg=CYAN,font=("Segoe UI Symbol",20,"bold"),width=2,pady=7)
        mark.pack(fill="x",pady=(2,18))
        actions=[
            ("⌂","HOME",lambda:self.entry.focus_set()),
            ("◎","BROWSER",lambda:webbrowser.open("https://www.google.com")),
            ("▤","FILES",lambda:subprocess.Popen(["explorer.exe"])),
            ("▦","APPS",self._apps),
            ("⚙","SETTINGS",self._open_settings),
        ]
        for icon,label,command in actions:
            tile=tk.Frame(rail,bg=BG); tile.pack(fill="x",pady=5)
            btn=tk.Button(tile,text=icon,command=command,bg=PANEL,fg=BRIGHT,activebackground=FAINT,activeforeground=WHITE,relief="flat",font=("Segoe UI Symbol",16),width=3,pady=7,cursor="hand2")
            btn.pack()
            tk.Label(tile,text=label,bg=BG,fg=DIM,font=("Segoe UI",7,"bold")).pack(pady=(2,0))
            self._add_bounce(btn)
        tk.Frame(rail,bg=EDGE,height=1).pack(fill="x",pady=14)
        tk.Button(rail,text="MEM",command=lambda:self._quick_send("/memories"),bg=BG,fg=CYAN,activebackground=FAINT,relief="flat",font=("Segoe UI",8,"bold"),pady=6,cursor="hand2").pack(fill="x",pady=2)
    def _build_centre(self):
        centre=tk.Frame(self,bg=BG); self.centre_frame=centre; centre.grid(row=1,column=1,sticky="nsew",padx=(9,10),pady=10)
        centre.grid_columnconfigure(0,weight=1); centre.grid_rowconfigure(2,weight=1)
        hero_head=tk.Frame(centre,bg=BG); hero_head.grid(row=0,column=0,sticky="ew",pady=(0,4))
        tk.Label(hero_head,text="YOUR VOICE SPACE",bg=BG,fg=WHITE,font=("Segoe UI",11,"bold")).pack(side="left")
        tk.Label(hero_head,text="Three live signals  ·  drag cards to arrange",bg=BG,fg=DIM,font=SMALL).pack(side="right")
        self.reactor=tk.Canvas(centre,bg=BG,highlightthickness=0,height=370,bd=0)
        self.reactor.grid(row=1,column=0,sticky="ew",pady=(0,5)); self.reactor.bind("<Configure>",lambda e:self._draw_reactor())
        transcript=self.panel(centre,"CONVERSATION")
        transcript.grid(row=2,column=0,sticky="nsew",pady=(0,8))
        self.log=tk.Text(transcript,bg="#171725",fg=WHITE,insertbackground=CYAN,font=("Segoe UI",10),relief="flat",wrap="word",height=8,bd=0,padx=8,pady=6)
        self.log.pack(fill="both",expand=True,padx=11,pady=(2,10)); self.log.configure(state="disabled")
        self.log.tag_configure("ARCANA",foreground=GREEN,font=("Segoe UI",10,"bold")); self.log.tag_configure("JARVIS",foreground=GREEN,font=("Segoe UI",10,"bold")); self.log.tag_configure("YOU",foreground=BRIGHT,font=("Segoe UI",10,"bold")); self.log.tag_configure("SYSTEM",foreground=DIM,font=("Segoe UI",9))
        cmd=tk.Frame(centre,bg=PANEL,highlightthickness=1,highlightbackground=EDGE,bd=0); cmd.grid(row=3,column=0,sticky="ew")
        cmd.grid_columnconfigure(1,weight=1)
        tk.Label(cmd,text="✦",bg=PANEL,fg=CYAN,font=("Segoe UI Symbol",16)).grid(row=0,column=0,padx=(12,6))
        self.entry=tk.Entry(cmd,bg=PANEL,fg=WHITE,insertbackground=CYAN,relief="flat",font=("Segoe UI",11),bd=0)
        self.entry.grid(row=0,column=1,sticky="ew",pady=12); self.entry.bind("<Return>",lambda e:self.send())
        self.listen_button=tk.Button(cmd,text="LISTEN",command=self.listen,bg=FAINT,fg=BRIGHT,activebackground=CYAN,relief="flat",font=BOLD,padx=11,pady=8,cursor="hand2"); self.listen_button.grid(row=0,column=2,padx=3)
        self.send_button=tk.Button(cmd,text="SEND",command=self.send,bg=CYAN,fg=BG,activebackground=BRIGHT,relief="flat",font=BOLD,padx=17,pady=8,cursor="hand2"); self.send_button.grid(row=0,column=3,padx=(3,7))
        self.voice_button=tk.Button(cmd,text="VOICE ON",command=self.toggle_voice,bg=PANEL,fg=GREEN,activebackground=FAINT,relief="flat",font=BOLD,padx=8,pady=8,cursor="hand2"); self.voice_button.grid(row=0,column=4,padx=(0,7))
        self.live_button=tk.Button(cmd,text="LIVE",command=self.toggle_live_voice,bg=PANEL,fg=CYAN,activebackground=FAINT,relief="flat",font=BOLD,padx=11,pady=8,cursor="hand2"); self.live_button.grid(row=0,column=5,padx=(0,9))
        tk.Label(centre,text="Live Talk streams mic audio to Gemini. System audio monitoring only drives the local rings.",bg=BG,fg=DIM,font=SMALL,anchor="w").grid(row=4,column=0,sticky="w",pady=(6,0))
    def _build_right(self):
        right=tk.Frame(self,bg=BG,width=304); self.right_frame=right; right.grid(row=1,column=2,sticky="nsew",padx=(0,17),pady=12); right.grid_propagate(False)
        right.grid_columnconfigure(0,weight=1)
        head=tk.Frame(right,bg=BG); head.grid(row=0,column=0,sticky="ew",pady=(0,8))
        tk.Label(head,text="DESKTOP",bg=BG,fg=WHITE,font=("Segoe UI",11,"bold")).pack(side="left")
        tk.Label(head,text="GLASS PANELS",bg=BG,fg=DIM,font=("Segoe UI",8,"bold")).pack(side="right")
        self.cards_host=tk.Frame(right,bg=BG); self.cards_host.grid(row=1,column=0,sticky="nsew"); right.grid_rowconfigure(1,weight=1); self.cards_host.grid_columnconfigure(0,weight=1)
        self.stats={}
        self.audio_card=self.panel(self.cards_host,"SYSTEM AUDIO  ·  LOCAL ONLY")
        self._register_dashboard_card("audio",self.audio_card)
        audio_body=tk.Frame(self.audio_card,bg=PANEL); audio_body.pack(fill="x",padx=11,pady=(2,10))
        self.system_audio_button=tk.Button(audio_body,text="START MONITOR",command=self._toggle_system_audio,bg=FAINT,fg=BRIGHT,activebackground=CYAN,relief="flat",font=("Segoe UI",8,"bold"),padx=9,pady=6,cursor="hand2")
        self.system_audio_button.pack(side="left")
        self.system_audio_status=tk.Label(audio_body,text="Off · audio stays local",bg=PANEL,fg=DIM,font=("Segoe UI",8),anchor="w"); self.system_audio_status.pack(side="left",padx=8)
        self.system_meter=tk.Canvas(audio_body,bg=PANEL,height=14,highlightthickness=0,bd=0); self.system_meter.pack(fill="x",pady=(8,0))
        self.stats_card=self.panel(self.cards_host,"SYSTEM PULSE")
        self._register_dashboard_card("stats",self.stats_card)
        for key in ("CPU","RAM","DISK"):
            line=tk.Frame(self.stats_card,bg=PANEL); line.pack(fill="x",padx=12,pady=4)
            tk.Label(line,text=key,bg=PANEL,fg=DIM,font=("Segoe UI",8,"bold")).pack(side="left")
            value=tk.Label(line,text="--",bg=PANEL,fg=WHITE,font=("Segoe UI",9,"bold")); value.pack(side="right"); self.stats[key]=value
            bar=tk.Canvas(self.stats_card,bg=FAINT,height=3,highlightthickness=0,bd=0); bar.pack(fill="x",padx=12,pady=(0,3)); self.stats[key+"_bar"]=bar
        self.weather_card=self.panel(self.cards_host,"WEATHER")
        self._register_dashboard_card("weather",self.weather_card)
        tk.Label(self.weather_card,text="Bengaluru  ·  Local",bg=PANEL,fg=BRIGHT,font=("Segoe UI",8,"bold")).pack(anchor="w",padx=12,pady=(3,1))
        self.weather_main=tk.Label(self.weather_card,text="Fetching weather…",bg=PANEL,fg=CYAN,font=("Segoe UI",12,"bold"),anchor="w"); self.weather_main.pack(fill="x",padx=12,pady=2)
        self.weather_detail=tk.Label(self.weather_card,text="Updating",bg=PANEL,fg=DIM,font=("Segoe UI",8),anchor="w",justify="left"); self.weather_detail.pack(fill="x",padx=12,pady=(0,6))
        self.news_card=self.panel(self.cards_host,"HEADLINES")
        self._register_dashboard_card("news",self.news_card)
        self.news_text=tk.Text(self.news_card,height=4,bg=PANEL,fg=WHITE,font=("Segoe UI",8),wrap="word",relief="flat",bd=0)
        self.news_text.pack(fill="both",expand=True,padx=11,pady=(2,7)); self.news_text.insert("end","Finding headlines…"); self.news_text.configure(state="disabled")
        tk.Button(self.news_card,text="REFRESH",command=self._fetch_news,bg=PANEL,fg=CYAN,activebackground=FAINT,relief="flat",font=("Segoe UI",8,"bold"),bd=0,cursor="hand2").pack(anchor="e",padx=10,pady=(0,5))
        self.reminder_card=self.panel(self.cards_host,"REMINDERS")
        self._register_dashboard_card("reminders",self.reminder_card)
        self.reminder_text=tk.Label(self.reminder_card,text="No reminders set",bg=PANEL,fg=WHITE,font=("Segoe UI",8),justify="left",anchor="w",wraplength=255); self.reminder_text.pack(fill="x",padx=11,pady=(3,6))
        tk.Button(self.reminder_card,text="+ ADD",command=self._add_reminder,bg=FAINT,fg=BRIGHT,relief="flat",font=("Segoe UI",8,"bold"),pady=4,cursor="hand2").pack(anchor="e",padx=10,pady=(0,6))
        order={key:index for index,key in enumerate(self.dashboard_order)}
        self.dashboard_cards.sort(key=lambda pair:order.get(pair[0],len(order)+len(self.dashboard_cards)))
        for row,(_,card) in enumerate(self.dashboard_cards):
            card.grid(row=row,column=0,sticky="ew",pady=5)
        self.dashboard_order=[key for key,_ in self.dashboard_cards]

    def _build_bottom(self):
        bottom=tk.Frame(self,bg=BG); bottom.grid(row=2,column=0,columnspan=3,sticky="ew",padx=18,pady=(0,11))
        for label,command in (("MEMORIES",lambda:self._quick_send("/memories")),("CLEAR",lambda:self._quick_send("/clear")),("HELP",lambda:self._quick_send("/help")),("BROWSER",lambda:webbrowser.open("https://www.google.com"))):
            tk.Button(bottom,text=label,command=command,bg=PANEL,fg=DIM,activebackground=FAINT,activeforeground=CYAN,relief="flat",font=("Segoe UI",8,"bold"),padx=11,pady=6,cursor="hand2").pack(side="left",padx=(0,6))
        self.wake_button=tk.Button(bottom,text="WAKE OFF",command=self._toggle_wake_word,bg=PANEL,fg=BRIGHT,activebackground=FAINT,relief="flat",font=("Segoe UI",8,"bold"),padx=10,pady=6,cursor="hand2"); self.wake_button.pack(side="right",padx=(6,0))
        tk.Button(bottom,text="CONNECTIONS",command=self._open_connections,bg=PANEL,fg=CYAN,activebackground=FAINT,relief="flat",font=("Segoe UI",8,"bold"),padx=10,pady=6,cursor="hand2").pack(side="right",padx=(6,0))
        tk.Button(bottom,text="SETTINGS",command=self._open_settings,bg=PANEL,fg=CYAN,activebackground=FAINT,relief="flat",font=("Segoe UI",8,"bold"),padx=10,pady=6,cursor="hand2").pack(side="right",padx=(6,0))
        tk.Label(bottom,text="ARCA  ·  YOUR VOICE, YOUR FLOW",bg=BG,fg=DIM,font=("Segoe UI",8,"bold")).pack(side="right",padx=12)
    def _responsive_layout(self,event=None):
        if event is not None and event.widget is not self: return
        width=self.winfo_width()
        if width < 1120 or not self.show_nav:
            if hasattr(self,"nav_frame"): self.nav_frame.grid_remove()
        elif hasattr(self,"nav_frame"):
            self.nav_frame.grid()
        if hasattr(self,"right_frame"):
            if self.show_right: self.right_frame.grid()
            else: self.right_frame.grid_remove()

    def _hex_mix(self, color, mix):
        rgb=[int(color.lstrip("#")[i:i+2],16) for i in (0,2,4)]
        return "#" + "".join(f"{round(ch+(255-ch)*mix):02x}" for ch in rgb)

    def _apply_accent(self, color, persist=True):
        global CYAN, BRIGHT, FAINT, EDGE
        old={CYAN:color,BRIGHT:self._hex_mix(color,.38),FAINT:self._hex_mix(color,.86),EDGE:self._hex_mix(color,.56)}
        CYAN=color; BRIGHT=self._hex_mix(color,.38); FAINT=self._hex_mix(color,.86); EDGE=self._hex_mix(color,.56)
        self.theme_accent=color
        if persist: self._save_settings()
        for widget in self._walk_widgets(self):
            for option in ("bg","background","fg","foreground","activebackground","activeforeground","highlightbackground","insertbackground"):
                try:
                    current=widget.cget(option)
                    if current in old: widget.configure(**{option:old[current]})
                except (tk.TclError,TypeError): pass
        if hasattr(self,"log"):
            for tag,foreground in (("ARCANA",GREEN),("JARVIS",GREEN),("YOU",BRIGHT),("SYSTEM",DIM)):
                self.log.tag_configure(tag,foreground=foreground)
        if hasattr(self,"reactor"): self._draw_reactor()

    def _walk_widgets(self,parent):
        for child in parent.winfo_children():
            yield child
            yield from self._walk_widgets(child)
    def _save_settings(self):
        self.settings_data.update({"accent":self.theme_accent,"voice_name":self.voice_name,"voice_rate":self.voice_rate,"voice_volume":self.voice_volume,"response_style":self.response_style,"show_nav":self.show_nav,"show_right":self.show_right,"wake_word":self.wake_enabled,"dashboard_order":self.dashboard_order})
        os.makedirs(os.path.dirname(self.settings_path),exist_ok=True)
        with open(self.settings_path,"w",encoding="utf-8") as sf: json.dump(self.settings_data,sf,indent=2)

    def _choose_accent(self):
        dialog=tk.Toplevel(self); dialog.title("Arcana colors"); dialog.configure(bg=BG); dialog.resizable(False,False); dialog.transient(self); dialog.grab_set()
        tk.Label(dialog,text="CHOOSE YOUR ACCENT",bg=BG,fg=WHITE,font=("Segoe UI",11,"bold")).pack(anchor="w",padx=16,pady=(15,10))
        palette=("#70d7ff","#9b8cff","#ff86c8","#68e0b9","#ffb65c","#f27a72","#a7d66f","#e6e8f4")
        grid=tk.Frame(dialog,bg=BG); grid.pack(padx=12,pady=(0,8))
        for index,color in enumerate(palette):
            tk.Button(grid,bg=color,activebackground=color,relief="flat",width=5,height=2,command=lambda c=color:(self._apply_accent(c),dialog.destroy())).grid(row=index//4,column=index%4,padx=4,pady=4)
        tk.Button(dialog,text="CUSTOM COLOR…",command=lambda:self._pick_custom_color(dialog),bg=PANEL,fg=CYAN,relief="flat",font=BOLD,padx=12,pady=8).pack(fill="x",padx=16,pady=(3,15))

    def _pick_custom_color(self,dialog=None):
        chosen=colorchooser.askcolor(color=self.theme_accent,title="Choose Arcana accent",parent=dialog or self)[1]
        if chosen:
            self._apply_accent(chosen)
            if dialog: dialog.destroy()
            self._log("SYSTEM","Accent color updated.")
    def _add_bounce(self, button):
        button.bind("<Enter>",lambda e,b=button:b.configure(bg=FAINT,fg=BRIGHT))
        button.bind("<Leave>",lambda e,b=button:b.configure(bg=PANEL,fg=CYAN))
    def _enable_glass_backdrop(self):
        """Ask Windows 11 for its Desktop Acrylic backdrop, with a safe fallback."""
        try:
            hwnd=self.winfo_id(); value=ctypes.c_int(3)
            result=ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd,38,ctypes.byref(value),ctypes.sizeof(value))
            self._glass_enabled=(result==0)
        except (AttributeError,OSError,tk.TclError):
            self._glass_enabled=False

    def _register_dashboard_card(self,key,card):
        self.dashboard_cards.append((key,card))
        card._dashboard_key=key
        card._drag_handle.bind("<ButtonPress-1>",lambda e,c=card:setattr(self,"_dragging_card",c))
        card._drag_handle.bind("<ButtonRelease-1>",lambda e,c=card:self._finish_card_drag(e,c))
        card._drag_handle.bind("<Enter>",lambda e,h=card._drag_handle:h.configure(fg=CYAN))
        card._drag_handle.bind("<Leave>",lambda e,h=card._drag_handle:h.configure(fg=DIM))

    def _finish_card_drag(self,event,card):
        if not self.dashboard_cards or card not in [item[1] for item in self.dashboard_cards]: return
        cards=[item for item in self.dashboard_cards if item[1] is not card]
        pointer=event.y_root
        target=len(cards)
        for index,(_,other) in enumerate(cards):
            center=other.winfo_rooty()+max(1,other.winfo_height())/2
            if pointer<center: target=index; break
        cards.insert(target,(card._dashboard_key,card))
        self.dashboard_cards=cards
        for row,(_,item) in enumerate(cards):
            item.grid(row=row,column=0,sticky="ew",pady=5)
        self.dashboard_order=[key for key,_ in cards]
        self._save_settings()

    def _toggle_system_audio(self):
        if self.system_audio_active:
            if self.system_audio_stop_event: self.system_audio_stop_event.set()
            self.system_audio_active=False; self.system_audio_status.configure(text="Stopping…",fg=AMBER)
            self.system_audio_button.configure(text="START MONITOR",fg=BRIGHT); self._draw_reactor()
            return
        self.system_audio_active=True; self.system_level=0.0; self.system_audio_stop_event=threading.Event()
        self.system_audio_button.configure(text="STOP MONITOR",fg=AMBER)
        self.system_audio_status.configure(text="On · local level only",fg=GREEN)
        self._log("SYSTEM","System audio meter on. It measures speaker level locally and does not save or send audio.")
        self.system_audio_thread=threading.Thread(target=self._system_audio_worker,args=(self.system_audio_stop_event,),daemon=True); self.system_audio_thread.start()

    def _system_audio_worker(self,stop_event):
        error=None
        try:
            from providers.system_audio import run_system_audio_meter
            run_system_audio_meter(stop_event,lambda level:self._queue_system_audio_level(level))
        except Exception as exc: error=str(exc)
        if self.running: self.after(0,self._system_audio_finished,error,stop_event)
    def _queue_system_audio_level(self,level):
        if self.running:
            try:self.after(0,self._set_system_audio_level,level)
            except tk.TclError:pass

    def _set_system_audio_level(self,level):
        self.system_level=max(0.0,min(1.0,float(level)))

    def _system_audio_finished(self,error,stop_event):
        if stop_event is not self.system_audio_stop_event: return
        self.system_audio_active=False; self.system_audio_stop_event=None; self.system_audio_thread=None
        self.system_audio_button.configure(text="START MONITOR",fg=BRIGHT)
        self.system_audio_status.configure(text="Off · audio stays local",fg=DIM)
        if error: self._log("SYSTEM","System audio meter: "+error)
        self._draw_reactor()

    def _toggle_wake_word(self):
        self.wake_enabled=not self.wake_enabled
        self._save_settings()
        if self.wake_enabled:
            messagebox.showinfo("Wake word","Hey Arcana uses your microphone and transcribes locally on this PC. No standby audio is uploaded. Turn it off any time with the WAKE WORD button.",parent=self)
            self._start_wake_word()
        elif self.wake_stop_event:
            self.wake_stop_event.set()
            self._log("SYSTEM","Wake word off. Microphone standby stopped.")
        self.wake_button.configure(text="WAKE WORD ON" if self.wake_enabled else "WAKE WORD OFF",fg=GREEN if self.wake_enabled else BRIGHT)

    def _start_wake_word(self):
        if not self.wake_enabled or self.wake_active or self.busy or self.listening or self.live_active: return
        if self.speaking:
            self.after(1200,self._start_wake_word); return
        self.wake_active=True; self.wake_stop_event=threading.Event()
        self._log("SYSTEM","Wake word on. Say “Hey Arcana” to start; listening stays on this PC.")
        threading.Thread(target=self._wake_word_worker,args=(self.wake_stop_event,),daemon=True).start()

    def _wake_word_worker(self,stop_event):
        try: listen_for_wake_word(stop_event,lambda:self.after(0,self._wake_detected,stop_event))
        except Exception as exc:
            if self.running: self.after(0,self._wake_failed,str(exc))

    def _wake_detected(self,stop_event):
        if not self.running or not self.wake_enabled or stop_event is not self.wake_stop_event: return
        stop_event.set(); self.wake_active=False; self.wake_stop_event=None
        self._log("SYSTEM","I heard you. Listening for your request.")
        self.listen()

    def _wake_failed(self,error):
        self.wake_active=False; self.wake_enabled=False; self._save_settings()
        self.wake_button.configure(text="WAKE WORD OFF",fg=BRIGHT)
        self._log("SYSTEM","Wake word stopped: "+error)

    def _open_settings(self):
        dialog=tk.Toplevel(self); dialog.title("Arcana settings"); dialog.configure(bg=BG); dialog.resizable(False,False); dialog.transient(self); dialog.grab_set()
        tk.Label(dialog,text="VOICE",bg=BG,fg=CYAN,font=BOLD).grid(row=0,column=0,sticky="w",padx=16,pady=(16,6))
        tk.Label(dialog,text="Windows voice name (blank = default)",bg=BG,fg=WHITE,font=FONT).grid(row=1,column=0,sticky="w",padx=16)
        voice=tk.Entry(dialog,bg=PANEL,fg=WHITE,insertbackground=CYAN,width=34); voice.grid(row=2,column=0,sticky="ew",padx=16,pady=5); voice.insert(0,self.voice_name)
        tk.Label(dialog,text="Speed",bg=BG,fg=WHITE,font=FONT).grid(row=3,column=0,sticky="w",padx=16)
        rate=tk.Scale(dialog,from_=-10,to=10,orient="horizontal",bg=BG,fg=WHITE,troughcolor=FAINT,highlightthickness=0); rate.set(self.voice_rate); rate.grid(row=4,column=0,sticky="ew",padx=16)
        tk.Label(dialog,text="Volume",bg=BG,fg=WHITE,font=FONT).grid(row=5,column=0,sticky="w",padx=16)
        volume=tk.Scale(dialog,from_=0,to=100,orient="horizontal",bg=BG,fg=WHITE,troughcolor=FAINT,highlightthickness=0); volume.set(self.voice_volume); volume.grid(row=6,column=0,sticky="ew",padx=16)
        tk.Label(dialog,text="Response style",bg=BG,fg=WHITE,font=FONT).grid(row=7,column=0,sticky="w",padx=16,pady=(6,0))
        style=tk.StringVar(value=self.response_style); ttk.Combobox(dialog,textvariable=style,values=("Concise","Balanced","Detailed"),state="readonly",width=30).grid(row=8,column=0,sticky="ew",padx=16,pady=5)
        nav=tk.BooleanVar(value=self.show_nav); right=tk.BooleanVar(value=self.show_right)
        ttk.Checkbutton(dialog,text="Show quick launch and shortcuts",variable=nav).grid(row=9,column=0,sticky="w",padx=16,pady=3)
        ttk.Checkbutton(dialog,text="Show weather, news, and reminders",variable=right).grid(row=10,column=0,sticky="w",padx=16,pady=3)
        def save():
            self.voice_name=voice.get().strip(); self.voice_rate=int(rate.get()); self.voice_volume=int(volume.get()); self.response_style=style.get(); self.assistant.provider.response_style=self.response_style; self.show_nav=nav.get(); self.show_right=right.get(); self._save_settings(); self._responsive_layout(); dialog.destroy()
        tk.Button(dialog,text="SAVE SETTINGS",command=save,bg=FAINT,fg=BRIGHT,relief="flat",font=BOLD,padx=12,pady=8).grid(row=11,column=0,sticky="ew",padx=16,pady=(12,16))

    def _open_connections(self):
        dialog=tk.Toplevel(self); dialog.title("Arcana connections"); dialog.configure(bg=BG); dialog.resizable(False,False); dialog.transient(self); dialog.grab_set()
        tk.Label(dialog,text="GOOGLE SERVICES",bg=BG,fg=CYAN,font=BOLD).pack(anchor="w",padx=16,pady=(16,4))
        tk.Label(dialog,text="Connect through Google’s sign-in page. Arcana never receives your password. It requests read-only access for the services you select.",bg=BG,fg=WHITE,font=FONT,wraplength=420,justify="left").pack(fill="x",padx=16,pady=(0,8))
        saved=set(self.settings_data.get("google_services",["calendar","drive"]))
        selected={name:tk.BooleanVar(value=name in saved) for name in ("calendar","drive","gmail")}
        ttk.Checkbutton(dialog,text="Google Calendar — view upcoming events",variable=selected["calendar"]).pack(anchor="w",padx=16,pady=2)
        ttk.Checkbutton(dialog,text="Google Drive — list recent file names",variable=selected["drive"]).pack(anchor="w",padx=16,pady=2)
        ttk.Checkbutton(dialog,text="Gmail — read recent message metadata only",variable=selected["gmail"]).pack(anchor="w",padx=16,pady=2)
        tk.Label(dialog,text="Setup: create a Desktop OAuth client in Google Cloud, enable the selected APIs, and save its JSON as data/google_client_secret.json. Tokens stay on this PC in data/google_token.json.",bg=BG,fg=DIM,font=SMALL,wraplength=420,justify="left").pack(fill="x",padx=16,pady=(8,8))
        tk.Button(dialog,text="CONNECT GOOGLE",command=lambda:self._connect_google([key for key,var in selected.items() if var.get()]),bg=FAINT,fg=BRIGHT,relief="flat",font=BOLD,padx=12,pady=8).pack(fill="x",padx=16,pady=(0,12))
        tk.Label(dialog,text="INSTAGRAM",bg=BG,fg=CYAN,font=BOLD).pack(anchor="w",padx=16,pady=(4,4))
        tk.Label(dialog,text="Meta’s official API is for Creator and Business accounts. Personal accounts can open in a browser. Arcana never asks for your Instagram password.",bg=BG,fg=WHITE,font=FONT,wraplength=420,justify="left").pack(fill="x",padx=16,pady=(0,8))
        tk.Button(dialog,text="OPEN INSTAGRAM",command=lambda:self._open_url("https://www.instagram.com"),bg=PANEL,fg=CYAN,relief="flat",font=BOLD,padx=9,pady=7).pack(fill="x",padx=16,pady=(0,16))

    def _connect_google(self,services):
        if not services:
            messagebox.showinfo("Google services","Choose at least one service to connect.",parent=self); return
        if "gmail" in services and not messagebox.askyesno("Gmail permission","Arcana will read the subject, sender, and date of up to five recent messages; it will not fetch message bodies. Continue to Google’s consent screen?",parent=self): return
        self.settings_data["google_services"]=services; self._save_settings()
        self._log("SYSTEM","Opening Google’s sign-in flow…")
        threading.Thread(target=self._connect_google_worker,args=(services,),daemon=True).start()

    def _connect_google_worker(self,services):
        try:
            from providers.google_services import connect,get_service_data
            credentials=connect(services)
            summary=get_service_data(credentials,services)
            result="Google connected.\n\n"+"\n".join(summary or ["No items to show yet."])
            error=None
        except Exception as exc:
            result=""; error=str(exc)
        if self.running: self.after(0,self._show_google_result,result,error)

    def _show_google_result(self,result,error):
        if error:
            self._log("SYSTEM","Google connection: "+error)
            messagebox.showerror("Google connection",error,parent=self)
        else:
            self._log("SYSTEM","Google services connected.")
            messagebox.showinfo("Google services",result,parent=self)

    def _open_url(self, url):
        webbrowser.open_new_tab(url)

    def _open_daily_tabs(self):
        # Keep the daily set compact; every other site has its own shortcut.
        urls = ["https://www.youtube.com", "https://www.natomanga.com", "https://music.amazon.com", "https://chatgpt.com"]
        for url in urls:
            webbrowser.open_new_tab(url)

    def _media_key(self, virtual_key):
        # Windows media keys control whichever app currently owns the media session.
        try:
            ctypes.windll.user32.keybd_event(virtual_key, 0, 0, 0)
            ctypes.windll.user32.keybd_event(virtual_key, 0, 2, 0)
        except Exception as exc:
            messagebox.showerror("Media controls", f"Could not send media key: {exc}")

    def _weather_refresh_loop(self):
        if self.running:
            self._fetch_weather()
            self.after(900000, self._weather_refresh_loop)

    def _fetch_weather(self):
        def worker():
            try:
                url="https://wttr.in/Bengaluru?format=j1"
                req=urllib.request.Request(url,headers={"User-Agent":"JARVIS-HUD/1.0"})
                with urllib.request.urlopen(req,timeout=8) as response:
                    import json
                    data=json.loads(response.read(500000).decode("utf-8"))
                current=data["current_condition"][0]
                temp=current.get("temp_C","?")
                feels=current.get("FeelsLikeC","?")
                desc=(current.get("weatherDesc") or [{}])[0].get("value","Conditions unavailable")
                humidity=current.get("humidity","?")
                wind=current.get("windspeedKmph","?")
                text=f"{desc}  |  {temp}°C"
                detail=f"Feels like {feels}°C   •   Humidity {humidity}%\nWind {wind} km/h   •   Updated {datetime.now().strftime('%H:%M')}"
            except Exception:
                text="Weather unavailable"
                detail="Check your internet connection and try refresh."
            if self.running:
                self.after(0,lambda:(self.weather_main.configure(text=text),self.weather_detail.configure(text=detail)))
        threading.Thread(target=worker,daemon=True).start()

    def _fetch_news(self):
        def worker():
            feeds = ["https://feeds.bbci.co.uk/news/world/rss.xml", "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"]
            items=[]
            for url in feeds:
                try:
                    req=urllib.request.Request(url,headers={"User-Agent":"JARVIS-HUD/1.0"})
                    with urllib.request.urlopen(req,timeout=5) as response:
                        root=ET.fromstring(response.read(700000))
                    for item in root.findall(".//item"):
                        title=(item.findtext("title") or "").strip()
                        link=(item.findtext("link") or "").strip()
                        if title and (title,link) not in items: items.append((title,link))
                        if len(items)>=8: break
                except Exception:
                    continue
                if len(items)>=8: break
            if self.running: self.after(0,self._show_news,items)
        threading.Thread(target=worker,daemon=True).start()

    def _show_news(self, items):
        self.news_items=items
        self.news_text.configure(state="normal"); self.news_text.delete("1.0","end")
        if items:
            for i,(title,link) in enumerate(items[:5],1):
                self.news_text.insert("end",f"{i}. {title}\n\n")
            self.news_text.bind("<Double-Button-1>",self._open_selected_news)
        else: self.news_text.insert("end","News unavailable. Check your internet connection.")
        self.news_text.configure(state="disabled")

    def _open_selected_news(self,event=None):
        try:
            index=int(self.news_text.index("@%d,%d"%(event.x,event.y)).split(".")[0])-1
            if 0 <= index < min(5,len(self.news_items)) and self.news_items[index][1]: webbrowser.open(self.news_items[index][1])
        except Exception: pass

    def _refresh_news(self):
        if self.running:
            self._fetch_news(); self.after(1800000,self._refresh_news)

    def _add_reminder(self):
        title=simpledialog.askstring("New reminder","What should I remind you about?",parent=self)
        if not title or not title.strip(): return
        minutes=simpledialog.askinteger("Reminder time","Remind me in how many minutes?",parent=self,minvalue=1,maxvalue=10080)
        if minutes is None:return
        due=time.time()+minutes*60
        self.reminders.append({"title":title.strip(),"due":due})
        self._update_reminder_label()
        self._log("SYSTEM",f"Reminder set for {minutes} minute(s): {title.strip()}")

    def _update_reminder_label(self):
        if not self.reminders: text="No reminders set"
        else:
            soon=min(self.reminders,key=lambda r:r["due"]-time.time())
            left=max(0,int(soon["due"]-time.time()))
            text=f"{len(self.reminders)} active\nNext in {left//60}m {left%60}s: {soon['title']}"
        self.reminder_text.configure(text=text)

    def _check_reminders(self):
        if not self.running:return
        now=time.time(); due=[r for r in self.reminders if r["due"]<=now]
        self.reminders=[r for r in self.reminders if r["due"]>now]
        for reminder in due:
            messagebox.showinfo("Arcana Reminder",reminder["title"])
            self._log("SYSTEM","Reminder: "+reminder["title"])
        self._update_reminder_label()
        self.after(1000,self._check_reminders)

    def _draw_reactor(self):
        if not hasattr(self,"reactor"): return
        c=self.reactor; c.delete("all"); w=max(1,c.winfo_width()); h=max(1,c.winfo_height()); cx=w*.5; cy=h*.49
        scale=min(1.0,max(.65,(min(w,h*1.9)-30)/365))
        mic=max(self.input_level,.22 if self.listening else 0.0)
        voice=max(self.output_level,.04 if self.speaking else 0.0)
        system=self.system_level if self.system_audio_active else 0.0
        # Soft glows, fine orbit trails, and three independently driven rings.
        for i in range(54):
            angle=i*6.7+self.rot*.11; radius=(120+(i*29)%75)*scale
            px=cx+math.cos(math.radians(angle))*radius; py=cy+math.sin(math.radians(angle))*radius*.58
            c.create_oval(px-1,py-1,px+1,py+1,fill=EDGE if i%5 else CYAN,outline="")
        c.create_oval(cx-150*scale,cy-150*scale,cx+150*scale,cy+150*scale,fill="#181728",outline="")
        rings=[
            (126+system*30,SYSTEM_COLOR,system,"SYSTEM AUDIO"),
            (96+voice*28,GREEN,voice,"ARCANA"),
            (66+mic*26,CYAN,mic,"YOU"),
        ]
        for i,(radius,color,level,label) in enumerate(rings):
            r=radius*scale; swell=(2+level*18)*scale
            c.create_oval(cx-r-swell,cy-r-swell,cx+r+swell,cy+r+swell,outline=color,width=2+int(level*3))
            c.create_arc(cx-r-5,cy-r-5,cx+r+5,cy+r+5,start=(self.rot*(1 if i%2==0 else -1)+i*115)%360,extent=80+int(level*130),style="arc",outline=color,width=4)
        core=(26+max(mic,voice,system)*13)*scale
        c.create_oval(cx-core,cy-core,cx+core,cy+core,fill=PANEL,outline=BRIGHT,width=2)
        c.create_text(cx,cy,text="✦",fill=WHITE,font=("Segoe UI Symbol",int(28*scale),"bold"))
        state="SYSTEM AUDIO ON" if self.system_audio_active else ("LIVE TALK" if self.live_active else ("LISTENING" if self.listening else ("THINKING" if self.busy else "READY")))
        c.create_text(cx,cy-167*scale,text=state,fill=CYAN if self.live_active else WHITE,font=("Segoe UI",10,"bold"))
        legend_y=min(h-12,cy+174*scale)
        legend=[("YOU",CYAN),("ARCANA",GREEN),("PC AUDIO",SYSTEM_COLOR)]
        total=300; start=cx-total/2
        for i,(label,color) in enumerate(legend):
            xx=start+i*105
            c.create_oval(xx,legend_y-4,xx+8,legend_y+4,fill=color,outline="")
            c.create_text(xx+14,legend_y,text=label,fill=WHITE,font=("Segoe UI",8,"bold"),anchor="w")
    def _log(self,who,text,color=None):
        self.log.configure(state="normal"); self.log.insert("end",f"[{datetime.now():%H:%M:%S}] {who}\n{text}\n\n",who if who in ("ARCANA","JARVIS","YOU","SYSTEM") else "SYSTEM"); self.log.configure(state="disabled"); self.log.see("end")

    def listen(self):
        if self.busy or self.listening or self.live_active:
            return
        self.listening=True
        self.listen_button.configure(text="LISTENING…",state="disabled")
        self._log("SYSTEM","Listening. First use downloads a 36 MB offline speech model.")
        threading.Thread(target=self._listen_for_command,daemon=True).start()

    def _listen_for_command(self):
        try:
            text=listen_once()
            error=None
        except Exception as exc:
            text=""
            error=str(exc)
        self.after(0,self._finish_listening,text,error)

    def _finish_listening(self,text,error):
        self.listening=False
        self.listen_button.configure(text="LISTEN",state="normal")
        if self.wake_enabled: self.after(1200,self._start_wake_word)
        if error:
            self._log("SYSTEM",f"Voice input: {error}")
            return
        if text:
            self.entry.delete(0,"end")
            self.entry.insert(0,text)
            self.send()

    def toggle_voice(self):
        self.voice_enabled=not self.voice_enabled
        self.voice_button.configure(text="VOICE ON" if self.voice_enabled else "VOICE OFF")
        self._log("SYSTEM","Spoken replies enabled." if self.voice_enabled else "Spoken replies muted.")

    def toggle_live_voice(self):
        if self.live_active:
            self.live_button.configure(text="STOPPING…",state="disabled")
            self.live_stop_event.set()
            return
        if self.busy or self.listening:
            self._log("SYSTEM","Wait for the current reply or offline microphone to finish first.")
            return
        self.live_stop_event=threading.Event()
        self.live_active=True
        self.live_button.configure(text="LIVE STOP",fg=AMBER)
        self.listen_button.configure(state="disabled")
        self.send_button.configure(state="disabled")
        self.entry.configure(state="disabled")
        self._log("SYSTEM","Gemini 4 Live will receive microphone audio while Live Talk is active.")
        threading.Thread(target=self._live_voice_worker,args=(self.live_stop_event,),daemon=True).start()

    def _live_voice_worker(self,stop_event):
        error=None
        try:
            run_live_session(
                self.assistant.provider.client,
                stop_event,
                lambda text:self.after(0,self._log,"SYSTEM",text),
                lambda who,text:self.after(0,self._log,"ARCANA" if who=="JARVIS" else who,text),
                lambda speaker,level:self.after(0,self._set_voice_level,speaker,level),
            )
        except Exception as exc:
            error=str(exc)
        if self.running:
            self.after(0,self._finish_live_voice,error)

    def _set_voice_level(self,speaker,level):
        if speaker=="YOU": self.input_level=max(0.0,min(1.0,float(level)))
        else: self.output_level=max(0.0,min(1.0,float(level)))

    def _finish_live_voice(self,error):
        self.live_active=False
        self.live_stop_event=None
        self.live_button.configure(text="LIVE TALK",state="normal",fg=GREEN)
        self.listen_button.configure(state="normal")
        self.send_button.configure(state="normal")
        self.entry.configure(state="normal")
        if error:
            self._log("SYSTEM",f"Gemini 4 Live stopped: {error}")
        else:
            self._log("SYSTEM","Gemini 4 Live session ended.")
        if self.wake_enabled: self.after(1500,self._start_wake_word)

    def _speak_async(self,text):
        if self.voice_enabled and text:
            threading.Thread(target=self._speak_worker,args=(text,),daemon=True).start()

    def _speak_worker(self,text):
        self.speaking=True
        try:
            speak(text,self.voice_name,self.voice_rate,self.voice_volume)
        except Exception:
            if self.running:
                self.after(0,self._log,"SYSTEM","Voice output unavailable. Check Windows speech support.")
        finally:
            self.speaking=False

    def send(self):
        if self.live_active:
            self._log("SYSTEM","Stop Live Talk before sending a typed chat message.")
            return
        text=self.entry.get().strip()
        if not text or self.busy:return
        self.entry.delete(0,"end")
        local=self._local_command(text)
        if local is not None:
            self._log("YOU",text); self._log("ARCANA",local); self._speak_async(local); return
        self.busy=True; self._log("YOU",text); self.entry.configure(state="disabled")
        threading.Thread(target=self._reply,args=(text,),daemon=True).start()

    def _reply(self,text):
        try: reply,exit_flag=self.assistant.respond(text)
        except Exception: reply="I couldn't process that request. Check your connection and try again."; exit_flag=False
        self.after(0,self._finish_reply,reply,exit_flag)
    def _finish_reply(self,reply,exit_flag):
        self._log("ARCANA",reply); self._speak_async(reply); self.busy=False; self.entry.configure(state="normal"); self.entry.focus_set()
        if self.wake_enabled: self.after(1500,self._start_wake_word)
        if exit_flag:self.after(400,self.close)

    def _local_command(self,text):
        s=text.lower().strip()
        mapping={"open chrome":"chrome","open browser":"chrome","open edge":"msedge.exe","open vscode":"vscode","open vs code":"vscode","open visual studio code":"vscode","open notepad":"notepad.exe","open calculator":"calc.exe","open task manager":"taskmgr.exe","open files":"explorer.exe","open file explorer":"explorer.exe","open amazon music":"amazon_music","play amazon music":"amazon_music"}
        website_commands={"open youtube":"https://www.youtube.com","open manga":"https://www.mangadex.org","open mangadex":"https://mangadex.org","open natomanga":"https://www.natomanga.com","open reddit":"https://www.reddit.com","open chatgpt":"https://chatgpt.com","open youtube music":"https://music.youtube.com","open overframe":"https://overframe.gg/tier-list/warframes/","open warframe wiki":"https://wiki.warframe.com/","open edumerge":"https://login.edumerge.com/V2/login-page/","open edumerge login":"https://login.edumerge.com/V2/login-page/","open extramarks":"https://www.extramarks.com/view-all-notices","open extramarks notices":"https://www.extramarks.com/view-all-notices","open daily tabs":"__daily_tabs__"}
        if s in website_commands:
            if not messagebox.askyesno("Arcana action",f"Allow Arcana to open this website?\n\n{text}",parent=self): return "Okay, I cancelled that action."
            if website_commands[s] == "__daily_tabs__": self._open_daily_tabs(); return "Opening your daily websites in browser tabs."
            self._open_url(website_commands[s]); return f"Opening {s[5:]} in a browser tab."
        if s in mapping:
            if not messagebox.askyesno("Arcana action",f"Allow Arcana to open this app?\n\n{text}",parent=self): return "Okay, I cancelled that action."
            try:self._launch(mapping[s]); return f"Launching {s.replace('open ','')}…"
            except Exception as e:return f"Couldn't launch that app: {e}"
        return None
    def _quick_send(self,text): self.entry.delete(0,"end"); self.entry.insert(0,text); self.send()
    def _launch(self,name):
        if name=="chrome":
            webbrowser.open_new_tab("https://www.google.com")
        elif name=="amazon_music":
            webbrowser.open_new_tab("https://music.amazon.com")
        elif name=="vscode":
            code_cmd=shutil.which("code") or shutil.which("code.cmd")
            candidates=[os.path.join(os.environ.get("LOCALAPPDATA",""),"Programs","Microsoft VS Code","Code.exe"),r"C:\Program Files\Microsoft VS Code\Code.exe",r"C:\Program Files (x86)\Microsoft VS Code\Code.exe"]
            exe=code_cmd or next((path for path in candidates if path and os.path.isfile(path)),None)
            if exe and exe.lower().endswith(".cmd"): subprocess.Popen(["cmd.exe", "/c", exe], shell=False)
            elif exe: subprocess.Popen([exe],shell=False)
            else: raise FileNotFoundError("VS Code was not found. Install Visual Studio Code or enable its 'code' command in PATH.")
        else: subprocess.Popen([name],shell=False)
    def _apps(self): messagebox.showinfo("Quick launch","Try: open Chrome, open Edge, open VS Code, open Notepad, open Calculator, open Files, open Overframe, open Warframe Wiki, open Edumerge, open Extramarks, or open Natomanga. Music buttons control your active Windows media session.")

    def _tick(self):
        if not self.running:return
        now=datetime.now()
        self.topdate.configure(text=now.strftime("%a  %d %b %Y").upper())
        self.clock.configure(text=now.strftime("%H:%M:%S"))
        self.date.configure(text=now.strftime("%A").upper())
        vals={"CPU":psutil.cpu_percent(None),"RAM":psutil.virtual_memory().percent,"DISK":psutil.disk_usage(os.environ.get("SystemDrive","C:")+"\\").percent}
        for k,v in vals.items():
            if k not in self.stats: continue
            self.stats[k].configure(text=f"{v:.0f}%")
            bar=self.stats.get(k+"_bar")
            if bar:
                bar.delete("all"); width=max(1,bar.winfo_width())
                bar.create_rectangle(0,0,width*v/100,4,fill=CYAN,outline="")
        self.after(1000,self._tick)

    def _animate(self):
        if not self.running:return
        self.rot=(self.rot+2)%360; self.anim_phase=(self.anim_phase+1)%10000
        self.input_level*=.82; self.output_level*=.82; self.system_level*=.86
        if self.speaking and self.system_audio_active: self.output_level=max(self.output_level,self.system_level)
        self._draw_reactor()
        if hasattr(self,"system_meter"):
            self.system_meter.delete("all"); w=max(1,self.system_meter.winfo_width())
            self.system_meter.create_rectangle(0,2,w,12,fill=FAINT,outline="")
            if self.system_audio_active:self.system_meter.create_rectangle(0,2,w*self.system_level,12,fill=SYSTEM_COLOR,outline="")
        self._anim_after_id=self.after(45,self._animate)
    def close(self):
        if self.wake_stop_event: self.wake_stop_event.set()
        if self.system_audio_stop_event: self.system_audio_stop_event.set()
        if self.live_active:
            self.live_stop_event.set()
            self.after(250,self.close); return
        if self.busy or self.listening:
            messagebox.showinfo("Arcana","Wait for the current reply or microphone to finish before closing."); return
        if self.system_audio_thread and self.system_audio_thread.is_alive():
            self.after(120,self.close); return
        self.running=False
        if self._anim_after_id is not None:
            try:self.after_cancel(self._anim_after_id)
            except tk.TclError:pass
        try:self.store.close()
        finally:self.destroy()

def main():
    load_dotenv()
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Arcana", "GEMINI_API_KEY is missing. Add it to your .env file.")
        root.destroy()
        return
    os.makedirs("data", exist_ok=True)
    store = MemoryStore("data/jarvis.db")
    app = JarvisApp(Jarvis(GeminiProvider(key), store), store)
    app.mainloop()


if __name__ == "__main__":
    main()
