/*
 BLOOMCORE MODULE — Studio Touch Console v0.1.0
 Board: ESP32-S3, Arduino ESP32 core, USB CDC on boot enabled.
 Purpose: six independent capacitive touch pads -> USB press events.
 GPIO: 1,2,4,5,9,10 TOUCH; 6/8 OLED reserved; 7 LED reserved.
 Electrical: touch pads are signal only, never VCC/GND. No mains output.
 Diagnostics: HELLO, PING, GET STATUS, GET TOUCH, RECALIBRATE.
 Recovery: compile/upload from this standalone sketch. No battery needed.
*/
#include <Arduino.h>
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
 if(s=="HELLO")Serial.println("SLC|IDENTITY|fw=0.1.0|hw=ESP32-S3|touch=6");
 else if(s=="PING")Serial.println("SLC|PONG");
 else if(s=="GET STATUS")status();
 else if(s=="GET TOUCH")rawDump();
 else if(s=="RECALIBRATE")calibrate();
 else Serial.println("SLC|ERROR|unknown_command");
}
void setup(){
 Serial.begin(115200);
 delay(650);
 Serial.println("SLC|BOOT|fw=0.1.0");
 calibrate();
}
void loop(){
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
   if(pressed[i])Serial.printf("SLC|TOUCH|gpio=%d|event=press|raw=%lu\n",PINS[i],(unsigned long)raw);
  }
  if(!pressed[i]&&!candidate[i])base[i]=base[i]*0.9995f+(float)raw*0.0005f;
 }
}
