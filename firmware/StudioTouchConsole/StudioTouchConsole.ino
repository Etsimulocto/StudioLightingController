/*
 BLOOMCORE — Solar Light Mini 0.3.0
 ESP32-S3 Arduino core 3.x, native USB CDC 115200.
 GPIO4 ADC1: solar+ -> 120k -> ADC -> 75k -> common GND.
 100nF ADC to GND. Panel voltage = ADC mV * 2.6.
 Verify maximum panel voltage and divider output before connection.
 GPIO7 APA106 DIN via 220 ohm, short local wiring.
 RGB, RMT 10 MHz, 4/14 ticks, 100us latch.
 No battery, no long data bus, no mains control.
*/
#include <Arduino.h>
#include <Preferences.h>
#include "esp32-hal-rmt.h"
struct Settings { uint32_t magic; int mode,r,g,b,brightness,dusk,dawn,delaySec; };
static Settings cfg={0x534C3033,0,255,220,155,100,500,1000,5};
static Preferences prefs;
static bool rmtOK=false, lamp=false, autoLamp=false, pending=false, target=false, sampled=false, adcHigh=false;
static uint32_t since=0,lastSample=0,lastTelemetry=0;
static int adcMv=0, solarMv=0,rawAdc=0;
static String line;
static bool valid(const Settings &s){
 return s.magic==0x534C3033 && s.mode>=0&&s.mode<=2&&s.r>=0&&s.r<=255&&s.g>=0&&s.g<=255&&s.b>=0&&s.b<=255&&s.brightness>=0&&s.brightness<=100&&s.dusk>=0&&s.dawn>s.dusk&&s.dawn<=7800&&s.delaySec>=0&&s.delaySec<=600;
}
static void rgb(int r,int g,int b){
 if(!rmtOK)return;
 uint8_t values[3]={(uint8_t)r,(uint8_t)g,(uint8_t)b};rmt_data_t bits[24]={};
 for(int k=0;k<24;k++){bool v=values[k/8]&(1<<(7-k%8));bits[k].level0=1;bits[k].duration0=v?14:4;bits[k].level1=0;bits[k].duration1=v?4:14;}
 rmtWrite(7,bits,24,RMT_WAIT_FOR_EVER);delayMicroseconds(100);
}
static void render(){
 lamp=cfg.mode==1||(cfg.mode==2&&autoLamp&&sampled&&!adcHigh);
 rgb(lamp?cfg.r*cfg.brightness/100:0,lamp?cfg.g*cfg.brightness/100:0,lamp?cfg.b*cfg.brightness/100:0);
}
static void settings(){
 Serial.printf("SLM|CONFIG|mode=%d|r=%d|g=%d|b=%d|brightness=%d|dusk=%d|dawn=%d|delay=%d\n",cfg.mode,cfg.r,cfg.g,cfg.b,cfg.brightness,cfg.dusk,cfg.dawn,cfg.delaySec);
}
static void telemetry(){
 Serial.printf("SLM|STATUS|adc_mv=%d|solar_mv=%d|raw=%d|output=%d|pending=%d|target=%d|rmt=%d|adc_high=%d|sampled=%d\n",adcMv,solarMv,rawAdc,lamp,pending,target,rmtOK,adcHigh,sampled);
}
static void sample(){
 int sum=0,raw=0;
 for(int i=0;i<16;i++){sum+=analogReadMilliVolts(4);raw+=analogRead(4);}
 int mv=sum/16;rawAdc=raw/16;
 adcMv=sampled?(adcMv*3+mv)/4:mv;sampled=true;solarMv=(adcMv*26+5)/10;
 adcHigh=mv>=3000||rawAdc>=4000;
 bool want=autoLamp;
 if(adcHigh)want=false;
 else if(solarMv<=cfg.dusk)want=true;
 else if(solarMv>=cfg.dawn)want=false;
 if(want==autoLamp){pending=false;}
 else{
  if(!pending||target!=want){pending=true;target=want;since=millis();}
  if(millis()-since>=(uint32_t)cfg.delaySec*1000){autoLamp=want;pending=false;}
 }
 render();
}
static void command(String s){
 s.trim();s.toUpperCase();
 if(s=="HELLO"){Serial.println("SLM|IDENTITY|fw=0.3.0|hw=ESP32-S3|lights=1|solar=4");settings();telemetry();return;}
 if(s=="PING"){Serial.println("SLM|PONG");return;}
 if(s=="GET STATUS"){telemetry();return;}
 if(s=="GET CONFIG"){settings();return;}
 if(s=="SAVE"){size_t n=prefs.putBytes("config",&cfg,sizeof(cfg));Serial.println(n==sizeof(cfg)?"SLM|SAVED":"SLM|ERROR|save_failed");return;}
 if(s=="TEST RGB"){rgb(255,0,0);delay(350);rgb(0,255,0);delay(350);rgb(0,0,255);delay(350);render();Serial.println("SLM|TEST|RGB_COMPLETE");return;}
 int mode;
 if(sscanf(s.c_str(),"MODE %d",&mode)==1&&mode>=0&&mode<=2){cfg.mode=mode;pending=false;render();settings();telemetry();return;}
 Settings next=cfg;
 if(sscanf(s.c_str(),"SET %d %d %d %d %d %d %d %d",&next.mode,&next.r,&next.g,&next.b,&next.brightness,&next.dusk,&next.dawn,&next.delaySec)==8&&valid(next)){
 cfg=next;pending=false;render();settings();telemetry();return;}
 Serial.println("SLM|ERROR|invalid_command_or_range");
}
void setup(){
 Serial.begin(115200);
 prefs.begin("solar03",false);
 Settings loaded;
 if(prefs.getBytesLength("config")==sizeof(loaded)&&prefs.getBytes("config",&loaded,sizeof(loaded))==sizeof(loaded)&&valid(loaded))cfg=loaded;
 analogReadResolution(12);analogSetPinAttenuation(4,ADC_11db);
 rmtOK=rmtInit(7,RMT_TX_MODE,RMT_MEM_NUM_BLOCKS_1,10000000);
 if(rmtOK)rmtSetEOT(7,0);
 render();sample();Serial.println("SLM|BOOT|fw=0.3.0");settings();telemetry();
}
void loop(){
 while(Serial.available()){char c=Serial.read();if(c=='\n'||c=='\r'){if(line.length())command(line);line="";}else if(line.length()<120)line+=c;}
 uint32_t now=millis();
 if(now-lastSample>=200){lastSample=now;sample();}
 if(now-lastTelemetry>=1000){lastTelemetry=now;telemetry();}
}
