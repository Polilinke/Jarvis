"""Additional local utilities and approved desktop actions for Arcana."""
from __future__ import annotations
import ast, datetime as dt, html, operator, os, platform, re, shutil, socket, subprocess, urllib.parse, urllib.request, json
from pathlib import Path
import psutil
from fastapi import APIRouter, HTTPException

router = APIRouter()
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}

def _eval(node):
    if isinstance(node, ast.Expression): return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)): return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        a, b = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(b) > 8: raise ValueError("Exponent too large")
        return float(OPS[type(node.op)](a, b))
    if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY: return float(UNARY[type(node.op)](_eval(node.operand)))
    raise ValueError("Use basic arithmetic only")

@router.get("/calculate")
async def calculate(expression: str):
    try:
        if len(expression) > 120: raise ValueError("Expression too long")
        value = _eval(ast.parse(expression, mode="eval"))
        if not abs(value) < 1e100: raise ValueError("Result out of range")
        return {"expression": expression, "result": value}
    except Exception as exc: raise HTTPException(400, "Could not calculate: " + str(exc))

@router.get("/weather")
async def weather(city: str = "Bengaluru"):
    if len(city) > 100: raise HTTPException(400, "City name too long")
    try:
        url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name":city,"count":1,"language":"en","format":"json"})
        req = urllib.request.Request(url, headers={"User-Agent":"ArcanaDesktop/0.3"})
        with urllib.request.urlopen(req, timeout=10) as r: geo=json.loads(r.read(500000))
        places=geo.get("results") or []
        if not places: raise HTTPException(404, "City not found")
        p=places[0]
        params={"latitude":p["latitude"],"longitude":p["longitude"],"current":"temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m","timezone":"auto"}
        with urllib.request.urlopen("https://api.open-meteo.com/v1/forecast?"+urllib.parse.urlencode(params), timeout=10) as r: data=json.loads(r.read(500000))
        return {"city":p.get("name",city),"country":p.get("country",""),"timezone":data.get("timezone"),"current":data.get("current",{})}
    except HTTPException: raise
    except Exception as exc: raise HTTPException(502, "Weather unavailable: "+str(exc))

@router.get("/search")
async def web_search(q: str):
    q=q.strip()
    if not q or len(q)>180: raise HTTPException(400,"Enter a search up to 180 characters")
    try:
        url="https://html.duckduckgo.com/html/?"+urllib.parse.urlencode({"q":q})
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 ArcanaDesktop/0.3"})
        with urllib.request.urlopen(req,timeout=12) as r: page=r.read(1500000).decode("utf-8","replace")
        links=re.findall(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',page,re.I|re.S)
        snippets=re.findall(r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',page,re.I|re.S)
        clean=lambda x: html.unescape(re.sub(r"<[^>]+>","",x)).strip()
        return {"query":q,"results":[{"title":clean(t),"link":html.unescape(u),"snippet":clean(snippets[i]) if i<len(snippets) else ""} for i,(u,t) in enumerate(links[:12])]}
    except Exception as exc: raise HTTPException(502,"Web search unavailable: "+str(exc))

@router.post("/automation/launch")
async def launch_app(payload: dict):
    allowed={"calculator":"calc.exe","notepad":"notepad.exe","paint":"mspaint.exe","explorer":"explorer.exe","settings":"ms-settings:"}
    name=str(payload.get("app","")).lower().strip()
    if name not in allowed: raise HTTPException(400,"App is not on Arcana's approved launch list")
    try:
        if name=="settings": os.startfile(allowed[name])
        else: subprocess.Popen([allowed[name]],close_fds=True)
        return {"success":True,"app":name}
    except Exception as exc: raise HTTPException(500,"Could not launch app: "+str(exc))

@router.get("/desktop/vitals")
async def desktop_vitals():
    try:
        memory=psutil.virtual_memory()
        disk=shutil.disk_usage(Path.home().anchor or "/")
        battery=psutil.sensors_battery() if hasattr(psutil,"sensors_battery") else None
        net=psutil.net_io_counters()
        return {"platform":platform.platform(),"hostname":socket.gethostname(),"cpu_percent":psutil.cpu_percent(interval=.15),"cpu_cores":psutil.cpu_count(logical=False),"cpu_threads":psutil.cpu_count(logical=True),"memory_percent":round(memory.percent,1),"memory_used_gb":round(memory.used/1024**3,2),"memory_total_gb":round(memory.total/1024**3,2),"disk_free_gb":round(disk.free/1024**3,1),"disk_total_gb":round(disk.total/1024**3,1),"process_count":len(psutil.pids()),"boot_time":dt.datetime.fromtimestamp(psutil.boot_time()).astimezone().isoformat(timespec="minutes"),"battery_percent":round(battery.percent,1) if battery else None,"battery_plugged":battery.power_plugged if battery else None,"network_sent_mb":round(net.bytes_sent/1024**2,1),"network_received_mb":round(net.bytes_recv/1024**2,1)}
    except Exception as exc: raise HTTPException(500,"System vitals unavailable: "+str(exc))
