#!/usr/bin/env python3
"""BloomCore Solar Light Mini v0.3.0. USB CDC, 115200, SLM identity.
One autonomous APA106 station; GPIO4 ADC with 120k/75k divider.
Tk UI only edits settings; firmware owns light and daylight decisions.
"""
import sys, time, queue, threading
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox
try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial=None

class App:
    def __init__(self,root):
        self.root=root; self.port=None; self.verified=False; self.gen=0
        self.events=queue.Queue(); self.last_hello=0
        root.title("BloomCore | Solar Light Mini 0.3"); root.geometry("620x650")
        self.connection=tk.StringVar(value="Disconnected — no hardware readings")
        self.portname=tk.StringVar()
        self.voltage=tk.StringVar(value="Solar: — V     GPIO4: — V")
        self.state=tk.StringVar(value="Output: unknown")
        self.raw=tk.StringVar(value="ADC: —")
        self.mode=tk.StringVar(value="OFF")
        self.color="#ffdc9b"; self.level=tk.IntVar(value=100)
        self.dusk=tk.StringVar(value="0.50"); self.dawn=tk.StringVar(value="1.00"); self.delay=tk.StringVar(value="5")
        self.bright=tk.StringVar(value="100%")
        frame=ttk.Frame(root,padding=12);frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="SOLAR LIGHT MINI",font=("Arial",18,"bold")).pack(anchor="w")
        ttk.Label(frame,textvariable=self.connection).pack(anchor="w")
        bar=ttk.Frame(frame);bar.pack(fill="x",pady=8)
        self.ports=ttk.Combobox(bar,textvariable=self.portname,width=14,state="readonly");self.ports.pack(side="left")
        for label,fn in [("Refresh",self.refresh),("Connect",self.connect),("Disconnect",self.disconnect)]:
            ttk.Button(bar,text=label,command=fn).pack(side="left",padx=3)
        sense=ttk.LabelFrame(frame,text="Live daylight sensor",padding=10);sense.pack(fill="x")
        ttk.Label(sense,textvariable=self.voltage,font=("Arial",16,"bold")).pack(anchor="w")
        self.meter=ttk.Progressbar(sense,maximum=7800);self.meter.pack(fill="x",pady=5)
        ttk.Label(sense,textvariable=self.raw).pack(anchor="w")
        ttk.Label(sense,textvariable=self.state).pack(anchor="w")
        controls=ttk.LabelFrame(frame,text="Light controls",padding=8);controls.pack(fill="x",pady=8)
        line=ttk.Frame(controls);line.pack(fill="x")
        for i,label in enumerate(["OFF","ON","AUTO"]):
            ttk.Radiobutton(line,text=label,value=label,variable=self.mode,command=lambda i=i:self.send("MODE %d"%i)).pack(side="left",padx=6)
        self.swatch=tk.Button(line,text="Choose RGB",bg=self.color,command=self.choose);self.swatch.pack(side="right")
        line=ttk.Frame(controls);line.pack(fill="x",pady=8)
        ttk.Label(line,text="Brightness").pack(side="left")
        tk.Scale(line,from_=0,to=100,orient="horizontal",variable=self.level,showvalue=True).pack(side="left",fill="x",expand=True)
        auto=ttk.LabelFrame(frame,text="Daylight thresholds (estimated panel voltage)",padding=8);auto.pack(fill="x")
        for i,(label,var) in enumerate([("Turn ON below (V)",self.dusk),("Turn OFF above (V)",self.dawn),("Delay both directions (sec)",self.delay)]):
            ttk.Label(auto,text=label).grid(row=i,column=0,sticky="w",pady=3)
            ttk.Entry(auto,textvariable=var,width=12).grid(row=i,column=1,padx=10)
        bar=ttk.Frame(frame);bar.pack(fill="x",pady=8)
        for label,fn in [("Apply",self.apply),("Save to ESP32",self.save),("Read settings",lambda:self.send("GET CONFIG")),("RGB test",lambda:self.send("TEST RGB")),("PING",lambda:self.send("PING"))]:
            ttk.Button(bar,text=label,command=fn).pack(side="left",padx=2)
        ttk.Label(frame,text="Diagnostics — live readings stay out of the event log").pack(anchor="w")
        self.logbox=tk.Text(frame,height=8,wrap="word");self.logbox.pack(fill="both",expand=True)
        self.refresh();root.after(100,self.tick);root.protocol("WM_DELETE_WINDOW",self.close)
        if "--connect" in sys.argv:
            self.portname.set(sys.argv[sys.argv.index("--connect")+1]);root.after(100,self.connect)
    def log(self,s):
        self.logbox.insert("end",s+"\n");self.logbox.see("end")
        if int(self.logbox.index("end-1c").split(".")[0])>1000:self.logbox.delete("1.0","101.0")
    def refresh(self):
        ports=[p.device for p in list_ports.comports()] if serial else []
        self.ports["values"]=ports
        if ports and self.portname.get() not in ports:self.portname.set(ports[0])
        if not serial:self.log("Install pyserial: py -m pip install pyserial")
    def connect(self):
        self.disconnect()
        if not serial or not self.portname.get():return
        try:
            p=serial.Serial(self.portname.get(),115200,timeout=.25,write_timeout=.25)
            self.port=p;self.connection.set("USB — checking Solar Light identity")
            threading.Thread(target=self.reader,args=(p,self.gen),daemon=True).start();self.last_hello=0
        except Exception as e:self.log(str(e))
    def reader(self,p,g):
        while p.is_open:
            try:
                s=p.readline().decode(errors="replace").strip()
                if s:self.events.put((g,s))
            except Exception as e:self.events.put((g,"ERROR "+str(e)));break
    def disconnect(self):
        self.gen+=1;self.verified=False
        if self.port:
            try:self.port.close()
            except Exception:pass
        self.port=None;self.connection.set("Disconnected — no hardware readings")
        self.voltage.set("Solar: — V     GPIO4: — V");self.state.set("Output: unknown");self.raw.set("ADC: —");self.meter["value"]=0
    def send(self,s,handshake=False):
        if not self.port or not (self.verified or handshake):
            self.log("Not connected: "+s);return False
        try:self.port.write((s+"\n").encode());self.log("> "+s);return True
        except Exception as e:self.log(str(e));self.disconnect();return False
    def choose(self):
        c=colorchooser.askcolor(self.color)[1]
        if c:self.color=c;self.swatch.configure(bg=c)
    def apply(self):
        try:
            a=round(float(self.dusk.get())*1000);b=round(float(self.dawn.get())*1000);d=int(self.delay.get())
            if not 0<=a<b<=7800 or not 0<=d<=600:raise ValueError("Require 0 <= dusk < dawn <= 7.8 V and delay 0–600 seconds")
            rgb=[int(self.color[j:j+2],16) for j in (1,3,5)]
            return self.send("SET %d %d %d %d %d %d %d %d"%(("OFF","ON","AUTO").index(self.mode.get()),*rgb,self.level.get(),a,b,d))
        except (ValueError,OverflowError,tk.TclError) as e:messagebox.showerror("Invalid settings",str(e));return False
    def save(self):
        if self.apply():self.send("SAVE")
    def handle(self,s):
        if s.startswith("ERROR "):self.log(s);self.disconnect();return
        if not s.startswith("SLM|"):return
        kind=s.split("|")[1]
        if kind!="STATUS":self.log(s)
        if kind=="IDENTITY" and "|lights=1|solar=4" in s:
            self.verified=True;self.connection.set("Connected — ESP32-S3 Solar Light Mini")
        if not self.verified:return
        d=dict(x.split("=",1) for x in s.split("|")[2:] if "=" in x)
        if kind=="CONFIG":
            self.mode.set(("OFF","ON","AUTO")[int(d["mode"])]);self.level.set(int(d["brightness"]))
            self.dusk.set("%.3f"%(int(d["dusk"])/1000));self.dawn.set("%.3f"%(int(d["dawn"])/1000));self.delay.set(d["delay"])
            self.color="#%02x%02x%02x"%(int(d["r"]),int(d["g"]),int(d["b"]));self.swatch.configure(bg=self.color)
        elif kind=="STATUS":
            a=int(d["adc_mv"]);v=int(d["solar_mv"])
            self.voltage.set("Solar: %.3f V     GPIO4: %.3f V"%(v/1000,a/1000));self.meter["value"]=v
            self.raw.set("ADC raw: "+d["raw"]+" / 4095"+("   WARNING: ADC near limit" if d["adc_high"]=="1" else ""))
            self.state.set("Output command: "+("ON" if d["output"]=="1" else "OFF")+(" | waiting to turn "+("ON" if d["target"]=="1" else "OFF") if d["pending"]=="1" else "")+(" | RMT OK" if d["rmt"]=="1" else " | RMT FAILED"))
    def tick(self):
        try:
            while True:
                g,s=self.events.get_nowait()
                if g==self.gen:
                    try:self.handle(s)
                    except (ValueError,KeyError,IndexError) as e:self.log("Protocol error: "+str(e))
        except queue.Empty:pass
        now=time.monotonic()
        if self.port and not self.verified and now-self.last_hello>2:self.send("HELLO",True);self.last_hello=now
        self.root.after(100,self.tick)
    def close(self):self.disconnect();self.root.destroy()
if __name__=="__main__":
    root=tk.Tk();App(root);root.mainloop()
