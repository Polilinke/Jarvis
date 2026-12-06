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

BG = "#090812"; PANEL = "#141220"; EDGE = "#342a4b"; CYAN = "#b48cff"
BRIGHT = "#eadfff"; DIM = "#9185a8"; FAINT = "#251d35"; WHITE = "#f4efff"
GREEN = "#8ce8cf"; AMBER = "#ffc879"
ACCENT_DEFAULT = CYAN
FONT = ("Consolas", 9); BOLD = ("Consolas", 9, "bold"); SMALL = ("Consolas", 8)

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
        self._apply_accent(self.theme_accent, persist=False)
        self.is_fullscreen=False; self.windowed_geometry="1440x900"; self._anim_after_id=None
        self.title("Arcana | Voice Companion"); self.geometry(self.windowed_geometry); self.minsize(760,620); self.configure(bg=BG)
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
        if self.wake_enabled: self.after(1800,self._start_wake_word)

    def panel(self, parent, title, **grid):
        box=tk.Frame(parent,bg=PANEL,highlightthickness=1,highlightbackground=EDGE)
        # The caller chooses pack() or grid(); never mix geometry managers here.
        if grid:
            box.grid_propagate(False)
        tk.Label(box,text=title,bg=PANEL,fg=CYAN,font=BOLD,anchor="w").pack(fill="x",padx=12,pady=(9,5))
        tk.Frame(box,bg=FAINT,height=1).pack(fill="x",padx=10)
        return box

    def _build_top(self):
        top=tk.Frame(self,bg=BG,height=54); top.grid(row=0,column=0,columnspan=12,sticky="ew",padx=14,pady=(8,4)); top.grid_propagate(False)
        tk.Label(top,text="✦  A R C A N A",bg=BG,fg=BRIGHT,font=("Consolas",17,"bold")).pack(side="left",padx=(4,18))
        self.topdate=tk.Label(top,text="",bg=BG,fg=DIM,font=BOLD); self.topdate.pack(side="left")
        self.topstatus=tk.Label(top,text="●  SYSTEM ONLINE  |  GEMINI LINK",bg=BG,fg=CYAN,font=BOLD); self.topstatus.pack(side="right",padx=(8,4))
        self.fullscreen_btn=tk.Button(top,text="⛶  FULLSCREEN [F11]",command=self.toggle_fullscreen,bg=PANEL,fg=CYAN,activebackground=FAINT,activeforeground=WHITE,relief="flat",font=BOLD,padx=10,pady=5,cursor="hand2")
        self.fullscreen_btn.pack(side="right",padx=8); self._add_bounce(self.fullscreen_btn)
        tk.Frame(self,bg=EDGE,height=1).grid(row=0,column=0,columnspan=12,sticky="sew",padx=16)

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
        nav=tk.Frame(self,bg=BG); self.nav_frame=nav; nav.grid(row=1,column=0,columnspan=2,sticky="nsew",padx=(14,6),pady=6)
        nav.grid_columnconfigure(0,weight=1)
        for label,cmd in [("⌂  HOME",lambda:None),("◎  BROWSER",lambda:webbrowser.open("https://www.google.com")),("▤  FILES",lambda:subprocess.Popen(["explorer.exe"])),("▦  APPS",self._apps),("⚙  TASK MANAGER",lambda:subprocess.Popen(["taskmgr.exe"]))]:
            b=tk.Button(nav,text=label,command=cmd,anchor="w",bg=PANEL,fg=BRIGHT,activebackground=FAINT,activeforeground=WHITE,relief="flat",font=BOLD,padx=12,pady=10,cursor="hand2")
            b.pack(fill="x",pady=3)
        sysbox=self.panel(nav,"SYSTEM MONITOR"); sysbox.pack(fill="x",pady=(14,8))
        self.stats={}
        for key in ("CPU","RAM","DISK","GPU"):
            row=tk.Frame(sysbox,bg=PANEL); row.pack(fill="x",padx=10,pady=7)
            tk.Label(row,text=key,bg=PANEL,fg=DIM,font=FONT).pack(side="left")
            val=tk.Label(row,text="--",bg=PANEL,fg=BRIGHT,font=BOLD); val.pack(side="right"); self.stats[key]=val
            bar=tk.Canvas(sysbox,height=4,bg=FAINT,highlightthickness=0); bar.pack(fill="x",padx=10); self.stats[key+"_bar"]=bar
        quick=self.panel(nav,"QUICK LAUNCH"); quick.pack(fill="x",pady=8)
        for label,cmd in [("CHROME",lambda:self._launch("chrome")),("EDGE",lambda:self._launch("msedge.exe")),("VS CODE",lambda:self._launch("vscode")),("NOTEPAD",lambda:self._launch("notepad.exe")),("CALCULATOR",lambda:self._launch("calc.exe")),("FILE EXPLORER",lambda:self._launch("explorer.exe")),("TASK MANAGER",lambda:self._launch("taskmgr.exe"))]:
            b=tk.Button(quick,text="▸  "+label,command=cmd,anchor="w",bg=PANEL,fg=CYAN,activebackground=FAINT,relief="flat",font=FONT,padx=8,pady=5,cursor="hand2")
            b.pack(fill="x",padx=7); self._add_bounce(b)
        webbox=self.panel(nav,"WEB SHORTCUTS"); webbox.pack(fill="x",pady=8)
        links=[("YOUTUBE","https://www.youtube.com"),("MANGADEX","https://mangadex.org"),("NATOMANGA","https://www.natomanga.com"),("REDDIT","https://www.reddit.com"),("CHATGPT","https://chatgpt.com"),("AMAZON MUSIC","https://music.amazon.com"),("YOUTUBE MUSIC","https://music.youtube.com"),("OVERFRAME","https://overframe.gg/tier-list/warframes/"),("WARFRAME WIKI","https://wiki.warframe.com/"),("EDUMERGE","https://login.edumerge.com/V2/login-page/"),("EXTRAMARKS NOTICES","https://www.extramarks.com/view-all-notices")]
        linkgrid=tk.Frame(webbox,bg=PANEL); linkgrid.pack(fill="x",padx=6,pady=6)
        for i,(label,url) in enumerate(links):
            # Each shortcut is a distinct outlined card; click anywhere on it to open the site.
            card=tk.Frame(linkgrid,bg=BG,highlightthickness=1,highlightbackground=EDGE)
            card.grid(row=i//2,column=i%2,sticky="nsew",padx=3,pady=3)
            b=tk.Button(card,text="↗  "+label,command=lambda u=url:self._open_url(u),bg=BG,fg=CYAN,activebackground=FAINT,activeforeground=WHITE,relief="flat",font=("Consolas",7,"bold"),padx=4,pady=9,cursor="hand2",anchor="center")
            b.pack(fill="both",expand=True)
            self._add_bounce(b)
            for widget in (card,):
                widget.bind("<Button-1>",lambda e,u=url:self._open_url(u)); widget.configure(cursor="hand2")
        linkgrid.grid_columnconfigure(0,weight=1,uniform="links"); linkgrid.grid_columnconfigure(1,weight=1,uniform="links")
        tk.Button(webbox,text="OPEN DAILY TABS",command=self._open_daily_tabs,bg=FAINT,fg=BRIGHT,activebackground=CYAN,relief="flat",font=BOLD,padx=7,pady=7,cursor="hand2").pack(fill="x",padx=7,pady=(0,8))
        todo=self.panel(nav,"UP NEXT"); todo.pack(fill="both",expand=True,pady=(4,0))
        for item in ("Maths homework","Biology revision","Badminton practice","Piano practice"):
            tk.Label(todo,text="□  "+item,bg=PANEL,fg=WHITE,font=FONT,anchor="w",wraplength=180).pack(fill="x",padx=10,pady=7)

    def _build_centre(self):
        centre=tk.Frame(self,bg=BG); centre.grid(row=1,column=2,columnspan=7,sticky="nsew",padx=5,pady=6)
        centre.grid_columnconfigure(0,weight=1); centre.grid_rowconfigure(1,weight=1)
        self.reactor=tk.Canvas(centre,bg=BG,highlightthickness=0,height=300); self.reactor.grid(row=0,column=0,sticky="ew")
        self.reactor.bind("<Configure>",lambda e:self._draw_reactor())
        transcript=self.panel(centre,"ARCANA  /  CONVERSATION"); transcript.grid(row=1,column=0,sticky="nsew",pady=(3,7))
        self.log=tk.Text(transcript,bg="#010810",fg=WHITE,insertbackground=CYAN,font=("Consolas",10),relief="flat",wrap="word",height=8)
        self.log.pack(fill="both",expand=True,padx=10,pady=8); self.log.configure(state="disabled")
        self.log.tag_configure("ARCANA",foreground=GREEN); self.log.tag_configure("JARVIS",foreground=GREEN); self.log.tag_configure("YOU",foreground=BRIGHT); self.log.tag_configure("SYSTEM",foreground=DIM)
        cmd=tk.Frame(centre,bg=PANEL,highlightthickness=1,highlightbackground=EDGE); cmd.grid(row=2,column=0,sticky="ew",pady=(0,2)); cmd.grid_columnconfigure(1,weight=1)
        tk.Label(cmd,text="›",bg=PANEL,fg=CYAN,font=("Consolas",16,"bold")).grid(row=0,column=0,padx=10)
        self.entry=tk.Entry(cmd,bg=PANEL,fg=BRIGHT,insertbackground=CYAN,relief="flat",font=("Consolas",11)); self.entry.grid(row=0,column=1,sticky="ew",pady=12); self.entry.bind("<Return>",lambda e:self.send())
        self.listen_button=tk.Button(cmd,text="LISTEN",command=self.listen,bg=FAINT,fg=BRIGHT,activebackground=CYAN,relief="flat",font=BOLD,padx=10,pady=8,cursor="hand2"); self.listen_button.grid(row=0,column=2,padx=(4,2))
        self.send_button=tk.Button(cmd,text="SEND",command=self.send,bg=FAINT,fg=BRIGHT,activebackground=CYAN,relief="flat",font=BOLD,padx=16,pady=8); self.send_button.grid(row=0,column=3,padx=2)
        self.voice_button=tk.Button(cmd,text="VOICE ON",command=self.toggle_voice,bg=FAINT,fg=BRIGHT,activebackground=CYAN,relief="flat",font=BOLD,padx=10,pady=8,cursor="hand2"); self.voice_button.grid(row=0,column=4,padx=(2,3))
        self.live_button=tk.Button(cmd,text="LIVE TALK",command=self.toggle_live_voice,bg=FAINT,fg=GREEN,activebackground=CYAN,relief="flat",font=BOLD,padx=10,pady=8,cursor="hand2"); self.live_button.grid(row=0,column=5,padx=(2,7))
        tk.Label(centre,text="LISTEN = offline mic • LIVE TALK = Gemini 4 voice (streams while active)",bg=BG,fg=DIM,font=SMALL).grid(row=3,column=0,sticky="w",pady=5)

    def _build_right(self):
        right=tk.Frame(self,bg=BG); self.right_frame=right; right.grid(row=1,column=9,columnspan=3,sticky="nsew",padx=(6,14),pady=6)
        clock=self.panel(right,"TIME & DATE"); clock.pack(fill="x",pady=(0,8))
        self.clock=tk.Label(clock,text="--:--:--",bg=PANEL,fg=CYAN,font=("Consolas",27)); self.clock.pack(anchor="w",padx=12,pady=(7,0))
        self.date=tk.Label(clock,text="",bg=PANEL,fg=BRIGHT,font=BOLD); self.date.pack(anchor="w",padx=13,pady=(0,12))
        weather=self.panel(right,"LIVE WEATHER"); weather.pack(fill="x",pady=7)
        tk.Label(weather,text="BENGALURU  /  LOCAL",bg=PANEL,fg=BRIGHT,font=BOLD).pack(anchor="w",padx=12,pady=(9,4))
        self.weather_main=tk.Label(weather,text="Fetching current weather…",bg=PANEL,fg=CYAN,font=("Consolas",12,"bold"),anchor="w")
        self.weather_main.pack(fill="x",padx=12,pady=3)
        self.weather_detail=tk.Label(weather,text="Connecting to weather service",bg=PANEL,fg=DIM,font=SMALL,anchor="w",justify="left")
        self.weather_detail.pack(fill="x",padx=12,pady=(0,9))
        tk.Button(weather,text="REFRESH WEATHER",command=self._fetch_weather,bg=FAINT,fg=BRIGHT,relief="flat",font=SMALL,pady=4,cursor="hand2").pack(fill="x",padx=9,pady=(0,8))
        news=self.panel(right,"LIVE NEWS"); news.pack(fill="x",pady=7)
        self.news_text=tk.Text(news,height=6,bg=PANEL,fg=WHITE,font=SMALL,wrap="word",relief="flat",bd=0)
        self.news_text.pack(fill="x",padx=9,pady=5); self.news_text.insert("end","Fetching headlines…"); self.news_text.configure(state="disabled")
        tk.Button(news,text="REFRESH NEWS",command=self._fetch_news,bg=FAINT,fg=BRIGHT,relief="flat",font=SMALL,pady=4).pack(fill="x",padx=9,pady=(0,7))
        music=self.panel(right,"MUSIC CONTROL"); music.pack(fill="x",pady=7)
        tk.Label(music,text="Control your active media session",bg=PANEL,fg=DIM,font=SMALL).pack(anchor="w",padx=10,pady=(6,3))
        mrow=tk.Frame(music,bg=PANEL); mrow.pack(fill="x",padx=7,pady=3)
        for label,key in [("PREV",0xB1),("PLAY / PAUSE",0xB3),("NEXT",0xB0)]:
            tk.Button(mrow,text=label,command=lambda k=key:self._media_key(k),bg=FAINT,fg=BRIGHT,relief="flat",font=SMALL,padx=3,pady=5).pack(side="left",expand=True,fill="x",padx=2)
        tk.Button(music,text="OPEN AMAZON MUSIC",command=lambda:self._open_url("https://music.amazon.com"),bg=PANEL,fg=CYAN,relief="flat",font=SMALL).pack(fill="x",padx=9,pady=(2,3))
        tk.Button(music,text="OPEN SPOTIFY",command=lambda:self._open_url("https://open.spotify.com"),bg=PANEL,fg=CYAN,relief="flat",font=SMALL).pack(fill="x",padx=9,pady=(0,6))
        rem=self.panel(right,"REMINDERS"); rem.pack(fill="x",pady=7)
        self.reminder_text=tk.Label(rem,text="No reminders set",bg=PANEL,fg=WHITE,font=SMALL,justify="left",anchor="w",wraplength=245)
        self.reminder_text.pack(fill="x",padx=10,pady=6)
        tk.Button(rem,text="+ ADD REMINDER",command=self._add_reminder,bg=FAINT,fg=BRIGHT,relief="flat",font=SMALL,pady=5).pack(fill="x",padx=9,pady=(0,7))
        notes=self.panel(right,"MEMORY / NOTES"); notes.pack(fill="both",expand=True,pady=(7,0))
        tk.Label(notes,text="Persistent memory is stored locally\nin data/arcana memory",bg=PANEL,fg=WHITE,font=FONT,justify="left").pack(anchor="w",padx=12,pady=10)
        tk.Button(notes,text="OPEN MEMORIES",command=lambda:self._quick_send("/memories"),bg=FAINT,fg=BRIGHT,relief="flat",font=BOLD,pady=7).pack(fill="x",padx=10,pady=4)

    def _build_bottom(self):
        bottom=tk.Frame(self,bg=BG); bottom.grid(row=2,column=0,columnspan=12,sticky="ew",padx=14,pady=(0,9))
        for label,cmd in [("MEMORIES",lambda:self._quick_send("/memories")),("CLEAR CHAT",lambda:self._quick_send("/clear")),("HELP",lambda:self._quick_send("/help")),("OPEN BROWSER",lambda:webbrowser.open("https://www.google.com")),("EXIT",self.close)]:
            tk.Button(bottom,text=label,command=cmd,bg=PANEL,fg=CYAN,activebackground=FAINT,relief="flat",font=BOLD,padx=18,pady=9).pack(side="left",padx=(0,8))
        tk.Button(bottom,text="✦  THEME",command=self._choose_accent,bg=PANEL,fg=CYAN,activebackground=FAINT,relief="flat",font=BOLD,padx=14,pady=9,cursor="hand2").pack(side="left",padx=(0,8))
        self.wake_button=tk.Button(bottom,text="WAKE WORD OFF",command=self._toggle_wake_word,bg=PANEL,fg=BRIGHT,activebackground=FAINT,relief="flat",font=BOLD,padx=10,pady=9,cursor="hand2"); self.wake_button.pack(side="left",padx=(0,8))
        tk.Button(bottom,text="SETTINGS",command=self._open_settings,bg=PANEL,fg=CYAN,activebackground=FAINT,relief="flat",font=BOLD,padx=12,pady=9,cursor="hand2").pack(side="left",padx=(0,8))
        tk.Button(bottom,text="CONNECTIONS",command=self._open_connections,bg=PANEL,fg=CYAN,activebackground=FAINT,relief="flat",font=BOLD,padx=10,pady=9,cursor="hand2").pack(side="left",padx=(0,8))
        tk.Label(bottom,text="ARCANA  •  VOICE COMPANION  •  GEMINI + LOCAL MEMORY",bg=BG,fg=DIM,font=SMALL).pack(side="right",pady=10)

    def _responsive_layout(self, event=None):
        if event is not None and event.widget is not self: return
        width=self.winfo_width()
        if width < 1120:
            for c in range(12): self.grid_columnconfigure(c,weight=1,uniform="col",minsize=0)
            for c in (0,1,9,10,11): self.grid_columnconfigure(c,weight=0,minsize=0)
            if hasattr(self,"nav_frame"): self.nav_frame.grid_remove()
            if hasattr(self,"right_frame"): self.right_frame.grid_remove()
        else:
            for c in range(12): self.grid_columnconfigure(c,weight=1,uniform="col",minsize=0)
            if hasattr(self,"nav_frame"):
                self.nav_frame.grid() if self.show_nav else self.nav_frame.grid_remove()
            if hasattr(self,"right_frame"):
                self.right_frame.grid() if self.show_right else self.right_frame.grid_remove()

    @staticmethod
    def _hex_mix(color, mix):
        rgb=[int(color.lstrip("#")[i:i+2],16) for i in (0,2,4)]
        return "#" + "".join(f"{round(ch+(255-ch)*mix):02x}" for ch in rgb)

    def _apply_accent(self, color, persist=True):
        global CYAN, BRIGHT, FAINT
        self.theme_accent=color; CYAN=color; BRIGHT=self._hex_mix(color,.34); FAINT=self._hex_mix(color,.83)
        if persist:
            os.makedirs(os.path.dirname(self.settings_path),exist_ok=True)
            self._save_settings()
        self.configure(bg=BG)
        try:
            self.log.tag_configure("ARCANA",foreground=GREEN); self.log.tag_configure("JARVIS",foreground=GREEN); self.log.configure(insertbackground=CYAN)
        except (AttributeError,tk.TclError): pass
        if hasattr(self,"reactor"): self._draw_reactor()

    def _save_settings(self):
        self.settings_data.update({"accent":self.theme_accent,"voice_name":self.voice_name,"voice_rate":self.voice_rate,"voice_volume":self.voice_volume,"response_style":self.response_style,"show_nav":self.show_nav,"show_right":self.show_right,"wake_word":self.wake_enabled})
        os.makedirs(os.path.dirname(self.settings_path),exist_ok=True)
        with open(self.settings_path,"w",encoding="utf-8") as sf: json.dump(self.settings_data,sf,indent=2)

    def _choose_accent(self):
        chosen=colorchooser.askcolor(color=self.theme_accent,title="Choose Arcana accent color",parent=self)[1]
        if chosen: self._apply_accent(chosen); self._log("SYSTEM","Arcana color updated.")

    def _add_bounce(self, button):
        # Small hover lift gives buttons a responsive, bouncy HUD feel.
        button.bind("<Enter>", lambda e,b=button: b.configure(bg=FAINT, fg=BRIGHT, pady=7))
        button.bind("<Leave>", lambda e,b=button: b.configure(bg=PANEL, fg=CYAN, pady=5))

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
        c=self.reactor; c.delete("all"); w=c.winfo_width() or 700; h=c.winfo_height() or 300
        x=w/2; y=max(110,h*.46); scale=min(1.0,max(.55,(min(w,h*2)-40)/330))
        mic=max(self.input_level,.22 if self.listening else 0.0); voice=max(self.output_level,.20 if self.busy and self.voice_enabled else 0.0)
        if self.speaking: voice=max(voice,.24+abs(math.sin(self.anim_phase/3))*.36)
        if self.live_active and mic<.025 and voice<.025: mic=.035+abs(math.sin(self.anim_phase/9))*.035
        for i in range(46):
            px=(i*97+23)%max(1,w); py=(i*53+13)%max(1,int(h*.82)); c.create_oval(px,py,px+2,py+2,fill=EDGE,outline="")
        rings=[(65+mic*34,CYAN,2+int(mic*3)),(91+voice*35,GREEN,2+int(voice*3)),(119+abs(math.sin(self.anim_phase/15))*4,EDGE,1)]
        for i,(radius,color,width) in enumerate(rings):
            r=radius*scale; wobble=math.sin(self.anim_phase/8+i*1.8)*(3+mic*7+voice*7)*scale
            c.create_oval(x-r-wobble,y-r-wobble,x+r+wobble,y+r+wobble,outline=color,width=width)
            c.create_arc(x-r-4,y-r-4,x+r+4,y+r+4,start=(self.rot*(1 if i!=1 else -1)+i*105)%360,extent=70+min(100,int((mic+voice)*110)),style="arc",outline=color,width=2)
        core=31*scale+min(19,(mic+voice)*18)*scale; c.create_oval(x-core,y-core,x+core,y+core,fill=PANEL,outline=CYAN,width=2)
        c.create_text(x,y-2,text="✦",fill=BRIGHT,font=("Segoe UI Symbol",int(25*scale),"bold"))
        c.create_text(x,y+65*scale,text="YOU  •  LIVE MIC",fill=CYAN,font=("Consolas",8,"bold"))
        c.create_text(x,y+91*scale,text="ARCANA  •  VOICE",fill=GREEN,font=("Consolas",8,"bold"))
        state="LISTENING TO YOU" if (self.live_active or self.listening) else ("SPEAKING" if self.busy and self.voice_enabled else ("THINKING" if self.busy else "READY"))
        c.create_text(x,y-148*scale,text=state,fill=AMBER if self.busy else BRIGHT,font=("Consolas",10,"bold"))
        c.create_text(x,y+137*scale,text="YOUR COLOR  •  YOUR VOICE  •  YOUR SPACE",fill=DIM,font=SMALL)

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
        now=datetime.now(); self.topdate.configure(text=now.strftime("%a  %d %b %Y  |  %H:%M:%S").upper()); self.clock.configure(text=now.strftime("%H:%M:%S")); self.date.configure(text=now.strftime("%A, %d %B %Y").upper())
        vals={"CPU":psutil.cpu_percent(None),"RAM":psutil.virtual_memory().percent,"DISK":psutil.disk_usage(os.environ.get("SystemDrive","C:")+"\\").percent,"GPU":None}
        for k,v in vals.items():
            self.stats[k].configure(text=(f"{v:.0f}%" if v is not None else "INTEGRATED"))
            bar=self.stats[k+"_bar"]; bar.delete("all")
            if v is not None:
                width=max(1,bar.winfo_width()); bar.create_rectangle(0,0,width*v/100,4,fill=CYAN,outline="")
        self.after(1000,self._tick)
    def _animate(self):
        if not self.running:return
        self.rot=(self.rot+3)%360; self.anim_phase=(self.anim_phase+1)%10000; self.input_level*=.78; self.output_level*=.78; self._draw_reactor(); self._anim_after_id=self.after(55,self._animate)
    def close(self):
        if self.wake_stop_event: self.wake_stop_event.set()
        if self.live_active:
            self.live_stop_event.set()
            self.after(250,self.close)
            return
        if self.busy or self.listening:
            messagebox.showinfo("Arcana","Wait for the current reply or microphone to finish before closing."); return
        self.running=False
        if self._anim_after_id is not None:
            try:self.after_cancel(self._anim_after_id)
            except tk.TclError:pass
        try:self.store.close()
        finally:self.destroy()

def main():
    load_dotenv(); key=os.getenv("GEMINI_API_KEY")
    if not key:
        root=tk.Tk(); root.withdraw(); messagebox.showerror("Arcana","GEMINI_API_KEY is missing. Add it to .env."); root.destroy(); return
    os.makedirs("data",exist_ok=True); store=MemoryStore("data/jarvis.db"); app=JarvisApp(Jarvis(GeminiProvider(key),store),store); app.mainloop()
if __name__=="__main__": main()
