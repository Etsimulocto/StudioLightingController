#!/usr/bin/env python3
"""
BLOOMCORE MODULE — Studio Lighting PC Mini v0.1.0
Run: python desktop/studio_lighting.py
Dependency: pyserial (optional for simulation).
Hardware: ESP32-S3 USB CDC @115200, SLC identity required.
Controls: three SIMULATED zones, no physical lamp switching.
Diagnostics: log, serial identity, port selection, GET TOUCH, PING.
Recovery: close app / unplug board; JSON config readable independently.
"""
import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox
try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "config" / "studio.json"
DEFAULT = {"zones":[{"id":"bellota","name":"Bellota Door"},{"id":"main","name":"Main Door"},{"id":"southwest","name":"SW Corner"}],
           "touch_map":{"1":"toggle:bellota","2":"toggle:main","4":"toggle:southwest","5":"all_on","9":"all_off","10":"toggle_all"}}
class StudioApp:
    def __init__(self, master):
        self.root=master
        master.title("STUDIO LIGHTING | BloomCore v0.1")
        master.geometry("660x590")
        self.config=json.loads(CFG.read_text()) if CFG.exists() else DEFAULT
        self.states={z["id"]:False for z in self.config["zones"]}
        self.events=queue.Queue()
        self.port=None
        self.worker=None
        self.active=False
        self.identified=False
        self.status=tk.StringVar(value="SIMULATION — no physical lights connected")
        self.portname=tk.StringVar()
        self.buttons={}
        self.actions=["toggle:bellota","toggle:main","toggle:southwest","all_on","all_off","toggle_all","none"]
        frame=ttk.Frame(master,padding=12)
        frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="STUDIO LIGHTING CONTROLLER",font=("Arial",17,"bold")).pack(anchor="w")
        ttk.Label(frame,textvariable=self.status).pack(anchor="w",pady=(4,12))
        bar=ttk.Frame(frame);bar.pack(fill="x",pady=3)
        self.combo=ttk.Combobox(bar,textvariable=self.portname,width=28,state="readonly")
        self.combo.pack(side="left")
        ttk.Button(bar,text="Refresh Ports",command=self.refresh).pack(side="left",padx=4)
        ttk.Button(bar,text="Connect",command=self.connect).pack(side="left",padx=4)
        ttk.Button(bar,text="Disconnect",command=self.disconnect).pack(side="left")
        ttk.Label(frame,text="LIGHT ZONES (simulation until receivers are installed)",font=("Arial",11,"bold")).pack(anchor="w",pady=(12,4))
        for z in self.config["zones"]:
            line=ttk.Frame(frame);line.pack(fill="x",pady=4)
            ttk.Label(line,text=z["name"],width=24).pack(side="left")
            b=ttk.Button(line,text="OFF",command=lambda x=z["id"]:self.action("toggle:"+x))
            b.pack(side="left")
            self.buttons[z["id"]]=b
            ttk.Label(line,text=z.get("position",""),foreground="gray").pack(side="left",padx=10)
        line=ttk.Frame(frame);line.pack(fill="x",pady=7)
        ttk.Button(line,text="ALL ON",command=lambda:self.action("all_on")).pack(side="left")
        ttk.Button(line,text="ALL OFF",command=lambda:self.action("all_off")).pack(side="left",padx=6)
        ttk.Button(line,text="TOGGLE ALL",command=lambda:self.action("toggle_all")).pack(side="left")
        ttk.Label(frame,text="TOUCH PAD ASSIGNMENTS",font=("Arial",11,"bold")).pack(anchor="w",pady=(12,4))
        mappings=ttk.Frame(frame);mappings.pack(fill="x")
        self.maps={}
        for i,gpio in enumerate([1,2,4,5,9,10]):
            ttk.Label(mappings,text="GPIO "+str(gpio)).grid(row=i//3,column=(i%3)*2,sticky="w",padx=(0,4),pady=3)
            v=tk.StringVar(value=self.config["touch_map"].get(str(gpio),"none"))
            self.maps[str(gpio)]=v
            ttk.Combobox(mappings,textvariable=v,values=self.actions,width=18,state="readonly").grid(row=i//3,column=(i%3)*2+1,padx=(0,12))
        tools=ttk.Frame(frame);tools.pack(fill="x",pady=7)
        ttk.Button(tools,text="Save Config",command=self.save).pack(side="left")
        ttk.Button(tools,text="PING",command=lambda:self.send("PING")).pack(side="left",padx=5)
        ttk.Button(tools,text="GET STATUS",command=lambda:self.send("GET STATUS")).pack(side="left")
        ttk.Button(tools,text="GET TOUCH",command=lambda:self.send("GET TOUCH")).pack(side="left",padx=5)
        ttk.Button(tools,text="RECALIBRATE",command=lambda:self.send("RECALIBRATE")).pack(side="left")
        ttk.Label(frame,text="DIAGNOSTICS / EVENT LOG",font=("Arial",11,"bold")).pack(anchor="w",pady=(8,4))
        self.logbox=tk.Text(frame,height=10,state="disabled",wrap="word")
        self.logbox.pack(fill="both",expand=True)
        self.log("V0.1 — simulated light states; no output drivers installed")
        self.refresh()
        master.after(70,self.drain)
        master.protocol("WM_DELETE_WINDOW",self.close)
    def log(self,msg):
        self.logbox.configure(state="normal")
        self.logbox.insert("end",msg+"\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")
    def refresh(self):
        ports=[p.device for p in list_ports.comports()] if list_ports else []
        self.combo["values"]=ports
        if ports and self.portname.get() not in ports:self.portname.set(ports[0])
        if not serial:self.log("Install pyserial to enable USB; simulation is available")
    def action(self,act):
        if act=="all_on":self.states={x:True for x in self.states}
        elif act=="all_off":self.states={x:False for x in self.states}
        elif act=="toggle_all":
            new=not all(self.states.values())
            self.states={x:new for x in self.states}
        elif act.startswith("toggle:"):
            zone=act[7:]
            if zone in self.states:self.states[zone]=not self.states[zone]
        elif act!="none":self.log("Unknown action "+act)
        for z,b in self.buttons.items():b.configure(text="ON" if self.states[z] else "OFF")
        self.log("SIMULATION "+act+" -> "+repr(self.states))
    def save(self):
        self.config["touch_map"]={k:v.get() for k,v in self.maps.items()}
        CFG.parent.mkdir(parents=True,exist_ok=True)
        CFG.write_text(json.dumps(self.config,indent=2)+"\n")
        self.log("Saved "+str(CFG))
    def connect(self):
        if not serial or not self.portname.get():return self.log("No serial port / pyserial")
        self.disconnect()
        try:
            self.port=serial.Serial(self.portname.get(),115200,timeout=.25,write_timeout=.25)
            self.active=True
            self.identified=False
            self.worker=threading.Thread(target=self.read_loop,daemon=True);self.worker.start()
            self.status.set("Connected to USB — verifying SLC identity")
            self.send("HELLO")
        except Exception as e:self.port=None;self.log("Connect error: "+str(e))
    def read_loop(self):
        while self.active and self.port:
            try:
                line=self.port.readline().decode("utf-8",errors="replace").strip()
                if line:self.events.put(("line",line))
            except Exception as e:
                self.events.put(("error",str(e)));break
    def send(self,cmd):
        if not self.port:return self.log("No USB connection: "+cmd)
        try:self.port.write((cmd+"\n").encode())
        except Exception as e:self.events.put(("error",str(e)))
    def drain(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=="error":
                    self.log("SERIAL ERROR: "+value);self.disconnect()
                else:self.on_line(value)
        except queue.Empty:pass
        self.root.after(70,self.drain)
    def on_line(self,line):
        self.log("USB "+line)
        if line.startswith("SLC|IDENTITY|"):
            self.identified=True
            self.status.set("ESP32 touch console verified — light outputs simulated")
        if not self.identified:return
        if line.startswith("SLC|TOUCH|") and "|event=press|" in line:
            fields=dict(x.split("=",1) for x in line.split("|")[2:] if "=" in x)
            gpio=fields.get("gpio","")
            act=self.maps.get(gpio)
            if act:self.action(act.get())
    def disconnect(self):
        self.active=False;self.identified=False
        if self.port:
            try:self.port.close()
            except Exception:pass
        self.port=None
        self.status.set("SIMULATION — no physical lights connected")
    def close(self):
        self.disconnect();self.root.destroy()
if __name__=="__main__":
    app=tk.Tk()
    StudioApp(app)
    app.mainloop()
