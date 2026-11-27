// AMB82-MINI Return Station -- supports both documented wiring variants.
// Direct 3.3V: sensor VCC -> VDD33, GND -> GND, Trig -> D2, Echo -> D1.
// Use direct wiring ONLY with a sensor verified for 3.3V supply and Echo logic.
// 5V sensor: VCC -> V_USB; Echo MUST use the documented 2.2k/3.3k divider.
// Power selection is physical wiring; this firmware cannot select or detect VCC.
// GPIO numbers below are Arduino pin IDs, not physical header positions.
#include "StationCore.h"
#include <stdlib.h>
#include <ctype.h>
static station::Core core;
static const int TRIG_PIN = 2; // D2 / PF7 -> sensor Trig
static const int ECHO_PIN = 1; // D1 / PF6 <- 3.3V-safe Echo signal
static char bootId[33],command[120],lastId[33]={};
static unsigned commandLen=0;static bool overflow=false;
static const char* lastResult="";
static void reply(const char* id,const char* result){Serial.print("@ACK {\"boot\":\"");Serial.print(bootId);Serial.print("\",\"id\":\"");Serial.print(id);Serial.print("\",\"result\":\"");Serial.print(result);Serial.println("\"}");}
static void processCommand(char* line){
    char op[20]={},id[33]={},arg[33]={},extra[2]={};
    int n=sscanf(line,"%19s %32s %32s %1s",op,id,arg,extra);
    if(!strcmp(op,"EVENT_ACK")){if(n==3&&!strcmp(id,bootId))core.ack(strtoul(arg,nullptr,10));return;}
    bool valid=strlen(id)==32;for(int i=0;id[i];i++)if(!isxdigit((unsigned char)id[i]))valid=false;
    if(!valid)return;
    if(!strcmp(id,lastId)){reply(id,lastResult);return;}
    const char* result="REJECTED";
    if(!strcmp(op,"BASELINE")&&n==2)result=core.beginBaseline(millis())?"ACCEPTED":"BUSY";
    if(!strcmp(op,"REMINDER")&&n==3){char* end;unsigned long v=strtoul(arg,&end,10);if(*arg&&!*end&&v>=5&&v<=3600)result=core.setReminder(v)?"COMPLETE":"REJECTED";}
    strncpy(lastId,id,32);lastResult=result;reply(id,result);
}
static void readCommands(){
    for(int n=0;n<128&&Serial.available();n++){
        char c=Serial.read();if(c=='\r')continue;
        if(c=='\n'){if(!overflow){command[commandLen]=0;processCommand(command);}commandLen=0;overflow=false;}
        else if(commandLen<sizeof(command)-1&&!overflow)command[commandLen++]=c;else overflow=true;
    }
}
static void emitStatus(uint32_t now){
    Serial.print("@STATE {\"protocol\":1,\"boot\":\"");Serial.print(bootId);Serial.print("\",\"ms\":");Serial.print(now);
    Serial.print(",\"status\":\"");Serial.print(core.status());Serial.print("\",\"raw_cm\":");if(core.valid)Serial.print(core.raw,2);else Serial.print("null");
    Serial.print(",\"filtered_cm\":");if(core.valid&&core.count==5)Serial.print(core.filtered,2);else Serial.print("null");
    Serial.print(",\"baseline_cm\":");if(core.calibrated)Serial.print(core.baseline,2);else Serial.print("null");
    Serial.print(",\"firmware\":\"0.2.0\",\"decision_reason\":\"");Serial.print(core.reason());
    Serial.print("\",\"confirmed_place\":\"");Serial.print(core.confirmed());Serial.print("\",\"window_samples\":");Serial.print(core.recentCount);
    Serial.print(",\"valid_samples\":");Serial.print(core.windowGood);Serial.print(",\"present_votes\":");Serial.print(core.presentVotes);
    Serial.print(",\"empty_votes\":");Serial.print(core.emptyVotes);Serial.print(",\"required_votes\":");Serial.print(station::Core::REQUIRED);
    Serial.print(",\"reminder_s\":");Serial.print(core.reminder/1000);Serial.print(",\"loan_ms\":");if(core.loan)Serial.print(uint32_t(now-core.loanAt));else Serial.print("null");
    Serial.print(",\"cal_progress\":");Serial.print(core.calCount);Serial.print(",\"cal_result\":\"");Serial.print(core.calResult);
    Serial.print("\",\"pending_events\":");Serial.print(core.size);Serial.print(",\"evicted_events\":");Serial.print(core.evicted);Serial.println("}");
    if(core.size){const auto& e=core.events[core.head];Serial.print("@EVENT {\"boot\":\"");Serial.print(bootId);Serial.print("\",\"seq\":");Serial.print(e.seq);Serial.print(",\"ms\":");Serial.print(e.ms);Serial.print(",\"kind\":\"");Serial.print(e.kind);Serial.print("\",\"duration_ms\":");Serial.print(e.duration);Serial.println("}");}
}
void setup(){
    Serial.begin(115200);pinMode(TRIG_PIN,OUTPUT);digitalWrite(TRIG_PIN,LOW);pinMode(ECHO_PIN,INPUT);
    pinMode(LED_B,OUTPUT);pinMode(LED_G,OUTPUT);digitalWrite(LED_B,LOW);digitalWrite(LED_G,LOW);
    useRealRandomGenerator(true);snprintf(bootId,sizeof(bootId),"%08lx%08lx%08lx%08lx",(unsigned long)random(0x7fffffffL),(unsigned long)random(0x7fffffffL),(unsigned long)random(0x7fffffffL),(unsigned long)random(0x7fffffffL));
}
void loop(){
    static uint32_t lastSample=0,lastReport=0;readCommands();uint32_t now=millis();
    if(uint32_t(now-lastSample)>=100){lastSample=now;digitalWrite(TRIG_PIN,LOW);delayMicroseconds(3);digitalWrite(TRIG_PIN,HIGH);delayMicroseconds(10);digitalWrite(TRIG_PIN,LOW);
        unsigned long pulse=pulseIn(ECHO_PIN,HIGH,30000);core.sample(pulse*.0343f/2,pulse!=0,millis());}
    now=millis();const char* state=core.status();
    digitalWrite(LED_G,!strcmp(state,"PRESENT")?HIGH:LOW);
    bool blue=!strcmp(state,"EMPTY")||(!strcmp(state,"OVERDUE")&&(now/250)%2)||(!strcmp(state,"SENSOR_ERROR")&&(now/750)%2);
    digitalWrite(LED_B,blue?HIGH:LOW);
    if(uint32_t(now-lastReport)>=250){lastReport=now;emitStatus(now);}delay(1);
}
