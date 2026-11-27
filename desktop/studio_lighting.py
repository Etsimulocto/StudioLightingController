#!/usr/bin/env python3
"""BloomCore Studio Lighting v0.2 — six APA106 lights, USB CDC 115200.
Firmware owns output, schedules and touch actions. UI reports commanded
state, not optical feedback. Simulation works without serial hardware.
"""
import json, time, queue, threading
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox
try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
ROOT=Path(__file__).resolve().parents[1]
CFG=ROOT/"config/studio.json"
NAMES=["Bellota Door","Main Door","SW Corner","Light 4","Light 5","Light 6"]
PINS=[1,2,4,5,9,10]
ACTIONS=["None"]+["Toggle "+str(i) for i in range(1,7)]+["All ON","All OFF"]
def minutes(s):
    h,m=map(int,s.split(":"))
    if not 0<=h<24 or not 0<=m<60: raise ValueError("Use HH:MM (24 hour)")
    return h*60+m
def hhmm(m): return "%02d:%02d"%divmod(int(m),60)
class App:
    def __init__(self,root):
        self.root=root; self.port=None; self.verified=False; self.events=queue.Queue(); self.generation=0
        self.rows=[]; self.maps=[]; self.last_hello=0; self.last_sync=0
        root.title("BloomCore | Studio Lighting v0.2"); root.geometry("940x660")
        self.status=tk.StringVar(value="SIMULATION — no physical output")
        self.portname=tk.StringVar()
        top=ttk.Frame(root,padding=10); top.pack(fill="x")
        ttk.Label(top,textvariable=self.status).pack(side="left")
        self.ports=ttk.Combobox(top,textvariable=self.portname,width=12,state="readonly"); self.ports.pack(side="right")
        ttk.Button(top,text="Connect",command=self.connect).pack(side="right")
        ttk.Button(top,text="Disconnect",command=self.disconnect).pack(side="right")
        ttk.Button(top,text="Refresh",command=self.refresh).pack(side="right")
        tabs=ttk.Notebook(root); tabs.pack(fill="both",expand=True,padx=10,pady=5)
        panel=ttk.Frame(tabs,padding=8); tabs.add(panel,text="Lights")
        diag=ttk.Frame(tabs,padding=8); tabs.add(diag,text="Diagnostics")
        touch=ttk.Frame(tabs,padding=8); tabs.add(touch,text="Touch controls")
        cfg=json.loads(CFG.read_text()) if CFG.exists() else {}
        zones=cfg.get("zones",[])
        for j,label in enumerate(["Light / name","Output","Color","Brightness %","Auto","ON","OFF","Timer min",""]):
            ttk.Label(panel,text=label).grid(row=0,column=j,padx=4)
        for i in range(6):
            name=tk.StringVar(value=zones[i]["name"] if i<len(zones) else NAMES[i])
            color=tk.StringVar(value="#ffdc9b"); level=tk.IntVar(value=100); on=tk.IntVar(value=0)
            schedule=tk.IntVar(value=0); start=tk.StringVar(value="17:00"); end=tk.StringVar(value="07:00")
            timer=tk.StringVar(value="15"); output=tk.StringVar(value="OFF")
            row=dict(name=name,color=color,level=level,on=on,schedule=schedule,start=start,end=end,timer=timer,output=output)
            self.rows.append(row); y=i+1
            ttk.Entry(panel,textvariable=name,width=17).grid(row=y,column=0,pady=10)
            ttk.Button(panel,textvariable=output,width=7,command=lambda i=i:self.toggle(i)).grid(row=y,column=1)
            b=tk.Button(panel,text="RGB",bg=color.get(),command=lambda i=i:self.choose(i)); b.grid(row=y,column=2); row["swatch"]=b
            ttk.Spinbox(panel,from_=0,to=100,textvariable=level,width=6).grid(row=y,column=3)
            ttk.Checkbutton(panel,variable=schedule).grid(row=y,column=4)
            ttk.Entry(panel,textvariable=start,width=6).grid(row=y,column=5)
            ttk.Entry(panel,textvariable=end,width=6).grid(row=y,column=6)
            t=ttk.Frame(panel);t.grid(row=y,column=7)
            ttk.Entry(t,textvariable=timer,width=4).pack(side="left")
            ttk.Button(t,text="Go",width=4,command=lambda i=i:self.timer(i)).pack(side="left")
            ttk.Button(panel,text="Apply",command=lambda i=i:self.apply(i)).grid(row=y,column=8,padx=4)
        controls=ttk.Frame(panel); controls.grid(row=8,column=0,columnspan=9,sticky="w",pady=12)
        for label,cmd in [("ALL ON",lambda:self.all_on(True)),("ALL OFF",lambda:self.all_on(False)),("Apply all",lambda:[self.apply(i) for i in range(6)]),("Save to ESP32",self.save),("Sync clock",self.sync)]:
            ttk.Button(controls,text=label,command=cmd).pack(side="left",padx=4)
        ttk.Label(panel,text="Schedules use 24-hour local time. Touch/manual override lasts until next schedule transition.").grid(row=9,column=0,columnspan=9,sticky="w")
        ttk.Label(panel,text="Apply sends settings; Save writes flash. Output is controller-reported, not measured light.").grid(row=10,column=0,columnspan=9,sticky="w")
        for i,pin in enumerate(PINS):
            v=tk.StringVar(value=ACTIONS[i+1]); self.maps.append(v)
            ttk.Label(touch,text="Pad %d / GPIO%d"%(i+1,pin)).grid(row=i,column=0,pady=6)
            ttk.Combobox(touch,textvariable=v,values=ACTIONS,state="readonly").grid(row=i,column=1)
            ttk.Button(touch,text="Apply",command=lambda i=i:self.send("SET MAP %d %d"%(i+1,ACTIONS.index(self.maps[i].get())))).grid(row=i,column=2)
        bar=ttk.Frame(diag);bar.pack(fill="x")
        for cmd in ["PING","GET STATUS","GET LIGHTS","GET TOUCH","RECALIBRATE","TEST RGB"]:
            ttk.Button(bar,text=cmd,command=lambda cmd=cmd:self.send(cmd)).pack(side="left",padx=2)
        self.logbox=tk.Text(diag,height=20,wrap="word");self.logbox.pack(fill="both",expand=True)
        self.refresh(); root.after(100,self.tick);root.protocol("WM_DELETE_WINDOW",self.close)
        if "--connect" in __import__("sys").argv:
            args=__import__("sys").argv;self.portname.set(args[args.index("--connect")+1]);root.after(100,self.connect)
    def log(self,s):
        self.logbox.insert("end",s+"\n"); self.logbox.see("end")
        if int(self.logbox.index("end-1c").split(".")[0])>1500:self.logbox.delete("1.0","201.0")
    def refresh(self):
        ports=[p.device for p in list_ports.comports()] if serial else []
        self.ports["values"]=ports
        if ports and self.portname.get() not in ports:self.portname.set(ports[0])
    def connect(self):
        self.disconnect()
        if not serial or not self.portname.get():return
        try:
            p=serial.Serial(self.portname.get(),115200,timeout=.25,write_timeout=.25)
            self.port=p; g=self.generation; self.status.set("USB — verifying identity")
            threading.Thread(target=self.reader,args=(p,g),daemon=True).start()
            self.last_hello=0
        except Exception as e:self.log(str(e))
    def reader(self,p,g):
        while p.is_open:
            try:
                line=p.readline().decode(errors="replace").strip()
                if line:self.events.put((g,line))
            except Exception as e:self.events.put((g,"ERROR "+str(e)));break
    def send(self,s,handshake=False):
        if self.port and (self.verified or handshake):
            try:self.port.write((s+"\n").encode());self.log("> "+s)
            except Exception as e:self.log(str(e));self.disconnect()
        else:self.log("SIMULATION: "+s)
    def disconnect(self):
        self.generation+=1;self.verified=False
        if self.port:self.port.close()
        self.port=None;self.status.set("SIMULATION — no physical output")
    def choose(self,i):
        r=self.rows[i];c=colorchooser.askcolor(r["color"].get())[1]
        if c:r["color"].set(c);r["swatch"].configure(bg=c)
    def apply(self,i):
        r=self.rows[i]
        try:
            c=r["color"].get().lstrip("#");rgb=[int(c[j:j+2],16) for j in (0,2,4)]
            level=r["level"].get()
            if not 0<=level<=100:raise ValueError("Brightness must be 0–100")
            a,b=minutes(r["start"].get()),minutes(r["end"].get())
            self.send("SET LIGHT %d %d %d %d %d %d %d %d %d"%(i+1,*rgb,level,r["on"].get(),r["schedule"].get(),a,b))
        except (ValueError,tk.TclError) as e:messagebox.showerror("Invalid settings",str(e))
    def toggle(self,i):
        r=self.rows[i]
        if self.verified:self.send("TOGGLE %d"%(i+1))
        else:
            r["on"].set(int(r["output"].get()=="OFF"));r["output"].set("ON" if r["on"].get() else "OFF")
    def all_on(self,on):
        self.send("ALL ON" if on else "ALL OFF")
        if not self.verified:
            for r in self.rows:r["on"].set(int(on));r["output"].set("ON" if on else "OFF")
    def timer(self,i):
        try:
            n=int(self.rows[i]["timer"].get())
            if not 1<=n<=1440:raise ValueError()
            self.send("TIMER %d %d"%(i+1,n))
        except ValueError:messagebox.showerror("Timer","Enter 1–1440 minutes")
    def save(self):
        cfg=json.loads(CFG.read_text()) if CFG.exists() else {}
        cfg["zones"]=[dict(id=i+1,name=r["name"].get()) for i,r in enumerate(self.rows)]
        CFG.write_text(json.dumps(cfg,indent=2)+"\n")
        self.send("SAVE")
    def sync(self):
        off=int(datetime.now().astimezone().utcoffset().total_seconds()/60)
        self.send("SET CLOCK %d %d"%(time.time(),off));self.last_sync=time.monotonic()
    def tick(self):
        try:
            while True:
                g,line=self.events.get_nowait()
                if g!=self.generation:continue
                self.log(line)
                if line.startswith("ERROR "):self.disconnect();continue
                if line.startswith("SLC|IDENTITY|") and "|lights=6" in line:
                    if not self.verified:
                        self.verified=True;self.status.set("CONNECTED — six APA106 outputs")
                        self.sync();self.send("GET LIGHTS")
                if not self.verified:continue
                if line.startswith("SLC|LIGHT|"):
                    d=dict(x.split("=",1) for x in line.split("|")[2:] if "=" in x)
                    r=self.rows[int(d["id"])-1]
                    r["on"].set(int(d["on"]));r["output"].set("ON" if int(d["output"]) else "OFF")
                    r["level"].set(int(d["brightness"]));r["schedule"].set(int(d["schedule"]))
                    r["start"].set(hhmm(d["start"]));r["end"].set(hhmm(d["end"]))
                    c="#%02x%02x%02x"%(int(d["r"]),int(d["g"]),int(d["b"]))
                    r["color"].set(c);r["swatch"].configure(bg=c)
                elif line.startswith("SLC|MAP|"):
                    d=dict(x.split("=",1) for x in line.split("|")[2:] if "=" in x)
                    self.maps[int(d["pad"])-1].set(ACTIONS[int(d["action"])])
        except queue.Empty:pass
        except (ValueError,KeyError,IndexError) as e:self.log("Protocol error: "+str(e))
        now=time.monotonic()
        if self.port and not self.verified and now-self.last_hello>2:self.send("HELLO",True);self.last_hello=now
        if self.verified and now-self.last_sync>60:self.sync()
        self.root.after(100,self.tick)
    def close(self):self.disconnect();self.root.destroy()
if __name__=="__main__":
    root=tk.Tk();App(root);root.mainloop()
