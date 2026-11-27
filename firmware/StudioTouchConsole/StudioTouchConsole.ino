/*
 BLOOMCORE MODULE — Studio Touch Console v0.2.0
 Board: ESP32-S3, Arduino ESP32 core, USB CDC on boot enabled.
 Purpose: six independent capacitive touch pads -> USB press events.
 GPIO: 1,2,4,5,9,10 TOUCH; 6/8 OLED reserved; 7 APA106 DATA.
 Electrical: touch pads are signal only, never VCC/GND. No mains output. Six RGB pixels, 10MHz RMT 4/14 ticks.
 Diagnostics: HELLO, PING, GET STATUS, GET TOUCH, RECALIBRATE.
 Recovery: compile/upload from this standalone sketch. No battery needed.
*/
#include <Arduino.h>
#include <Preferences.h>
#include "esp32-hal-rmt.h"
#include <time.h>
#include <sys/time.h>
struct Lamp { uint8_t r,g,b,level,on,scheduled; uint16_t start,end; };
static Lamp lamps[6];
static uint8_t mapping[6]={1,2,3,4,5,6};
static uint32_t deadline[6]={0};
static int8_t overrideState[6]={-1,-1,-1,-1,-1,-1};
static bool lastSchedule[6]={false};
static bool clockValid=false,rmtOK=false;
static int offsetMin=0;
static Preferences prefs;
static bool outputState(int i){
 Lamp &l=lamps[i];
 if(!l.scheduled) return l.on;
 if(!clockValid) return false;
 time_t now=time(nullptr)+offsetMin*60; struct tm t; gmtime_r(&now,&t);
 int m=t.tm_hour*60+t.tm_min;
 bool active=l.start==l.end?false:(l.start<l.end?m>=l.start&&m<l.end:m>=l.start||m<l.end);
 if(active!=lastSchedule[i]){overrideState[i]=-1;lastSchedule[i]=active;}
 return overrideState[i]>=0?overrideState[i]:active;
}
static void render(){
 if(!rmtOK)return;
 rmt_data_t bits[144]={}; int k=0;
 for(int i=0;i<6;i++){
 Lamp &l=lamps[i]; bool on=outputState(i);
 uint8_t rgb[3]={uint8_t(on?l.r*l.level/100:0),uint8_t(on?l.g*l.level/100:0),uint8_t(on?l.b*l.level/100:0)};
 for(int j=0;j<3;j++)for(int b=7;b>=0;b--){bool v=rgb[j]&(1<<b);bits[k].level0=1;bits[k].duration0=v?14:4;bits[k].level1=0;bits[k].duration1=v?4:14;k++;}
 }
 rmtWrite(7,bits,144,RMT_WAIT_FOR_EVER); delayMicroseconds(100);
}
static void report(int i){
 Lamp &l=lamps[i];
 Serial.printf("SLC|LIGHT|id=%d|r=%u|g=%u|b=%u|brightness=%u|on=%u|schedule=%u|start=%u|end=%u|output=%u\n",i+1,l.r,l.g,l.b,l.level,l.on,l.scheduled,l.start,l.end,outputState(i));
}
static void allReport(){for(int i=0;i<6;i++)report(i);for(int i=0;i<6;i++)Serial.printf("SLC|MAP|pad=%d|action=%u\n",i+1,mapping[i]);}
static void setOn(int i,bool on){outputState(i);lamps[i].on=on;overrideState[i]=on;deadline[i]=0;report(i);}
static void act(int a){if(a>=1&&a<=6)setOn(a-1,!outputState(a-1));else if(a==7||a==8){for(int i=0;i<6;i++)setOn(i,a==7);}render();}
static void initLights(){
 for(int i=0;i<6;i++)lamps[i]={255,220,155,100,0,0,1020,420};
 prefs.begin("studio02",false);
 if(prefs.getBytesLength("lamps")==sizeof(lamps))prefs.getBytes("lamps",lamps,sizeof(lamps));
 if(prefs.getBytesLength("map")==sizeof(mapping))prefs.getBytes("map",mapping,sizeof(mapping));
 rmtOK=rmtInit(7,RMT_TX_MODE,RMT_MEM_NUM_BLOCKS_2,10000000);
 if(rmtOK)rmtSetEOT(7,0);
 else Serial.println("SLC|ERROR|RMT_INIT");
 render();
}
static bool lightingCommand(String s){
 int i,r,g,b,v,on,sc,start,end; long long epoch; int off;
 if(s=="GET LIGHTS"){allReport();return true;}
 if(s=="ALL ON"||s=="ALL OFF"){act(s=="ALL ON"?7:8);return true;}
 if(s=="SAVE"){prefs.putBytes("lamps",lamps,sizeof(lamps));prefs.putBytes("map",mapping,sizeof(mapping));Serial.println("SLC|SAVED");return true;}
 if(sscanf(s.c_str(),"SET CLOCK %lld %d",&epoch,&off)==2&&epoch>1700000000&&off>=-840&&off<=840){struct timeval tv={(time_t)epoch,0};settimeofday(&tv,nullptr);offsetMin=off;clockValid=true;render();allReport();return true;}
 if(sscanf(s.c_str(),"SET LIGHT %d %d %d %d %d %d %d %d %d",&i,&r,&g,&b,&v,&on,&sc,&start,&end)==9&&i>=1&&i<=6&&r>=0&&r<=255&&g>=0&&g<=255&&b>=0&&b<=255&&v>=0&&v<=100&&(on==0||on==1)&&(sc==0||sc==1)&&start>=0&&start<1440&&end>=0&&end<1440){
 i--;lamps[i]={(uint8_t)r,(uint8_t)g,(uint8_t)b,(uint8_t)v,(uint8_t)on,(uint8_t)sc,(uint16_t)start,(uint16_t)end};overrideState[i]=-1;deadline[i]=0;render();report(i);return true;}
 if(sscanf(s.c_str(),"TOGGLE %d",&i)==1&&i>=1&&i<=6){act(i);return true;}
 if(sscanf(s.c_str(),"SET MAP %d %d",&i,&v)==2&&i>=1&&i<=6&&v>=0&&v<=8){mapping[i-1]=v;allReport();return true;}
 if(sscanf(s.c_str(),"TIMER %d %d",&i,&v)==2&&i>=1&&i<=6&&v>=1&&v<=1440){setOn(i-1,true);deadline[i-1]=millis()+(uint32_t)v*60000;render();return true;}
 if(s=="TEST RGB"){for(int c=0;c<3;c++){rmt_data_t bits[144]={};for(int k=0;k<144;k++){bool v=(k%24)/8==c;bits[k].level0=1;bits[k].duration0=v?14:4;bits[k].level1=0;bits[k].duration1=v?4:14;}if(rmtOK)rmtWrite(7,bits,144,RMT_WAIT_FOR_EVER);delay(350);}render();return true;}
 return false;
}
static void lightTick(){static uint32_t last=0;static int previous[6]={-1,-1,-1,-1,-1,-1};if(millis()-last<500)return;last=millis();for(int i=0;i<6;i++){if(deadline[i]&&(int32_t)(millis()-deadline[i])>=0)setOn(i,false);int state=outputState(i);if(state!=previous[i]){previous[i]=state;report(i);}}render();}

static const int PINS[6]={1,2,4,5,9,10};
static float base[6]={0};
static bool pressed[6]={false};
static uint32_t candidateSince[6]={0};
static bool candidate[6]={false};
static uint32_t lastSample=0;
static String input;
static void calibrate(){
  for(int i=0;i<6;i++){base[i]=0;pressed[i]=false;candidate[i]=false;candidateSince[i]=millis();}
  for(int n=0;n<100;n++){for(int i=0;i<6;i++)base[i]+=(float)touchRead(PINS[i]);delay(15);}
  for(int i=0;i<6;i++)base[i]/=100.0f;
  Serial.println("SLC|CALIBRATED|pads=6");
}
static void rawDump(){
 for(int i=0;i<6;i++){
  Serial.printf("SLC|TOUCHRAW|gpio=%d|raw=%lu|baseline=%.1f\n",PINS[i],(unsigned long)touchRead(PINS[i]),base[i]);
 }
}
static void status(){Serial.printf("SLC|STATUS|uptime_ms=%lu|touch=6\n",(unsigned long)millis());}
static void cmd(String s){
 s.trim();s.toUpperCase();
 if(s=="HELLO")Serial.println("SLC|IDENTITY|fw=0.2.0|hw=ESP32-S3|touch=6|lights=6");
 else if(s=="PING")Serial.println("SLC|PONG");
 else if(s=="GET STATUS")status();
 else if(s=="GET TOUCH")rawDump();
 else if(s=="RECALIBRATE")calibrate();
 else if(lightingCommand(s)){}
 else Serial.println("SLC|ERROR|unknown_command");
}
void setup(){
 Serial.begin(115200);
 delay(650);
 Serial.println("SLC|BOOT|fw=0.1.0");
 initLights();
 calibrate();
}
void loop(){
 lightTick();
 while(Serial.available()){
  char c=(char)Serial.read();
  if(c=='\n'||c=='\r'){if(input.length()){cmd(input);input="";}}
  else if(input.length()<96)input+=c;
 }
 uint32_t now=millis();
 if(now-lastSample<12)return;
 lastSample=now;
 for(int i=0;i<6;i++){
  uint32_t raw=touchRead(PINS[i]);
  // ESP32-S3 tested touch pads rise above baseline on contact.
  // Release hysteresis prevents repeated events.
  float delta=(float)raw-base[i];
  bool hit=pressed[i] ? delta>base[i]*0.10f : delta>base[i]*0.20f;
  if(hit!=candidate[i]){candidate[i]=hit;candidateSince[i]=now;}
  if(candidate[i]!=pressed[i] && now-candidateSince[i]>=60){
   pressed[i]=candidate[i];
   if(pressed[i])act(mapping[i]);
   if(pressed[i])Serial.printf("SLC|TOUCH|gpio=%d|event=press|raw=%lu\n",PINS[i],(unsigned long)raw);
  }
  if(!pressed[i]&&!candidate[i])base[i]=base[i]*0.9995f+(float)raw*0.0005f;
 }
}
