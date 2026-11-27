#pragma once
#include <stdint.h>
#include <math.h>
#include <string.h>
namespace station {
struct Event {uint32_t seq,ms,duration; const char* kind;};
struct Core {
    enum Place {UNKNOWN, EMPTY, PRESENT};
    Place place=UNKNOWN,candidate=UNKNOWN;
    bool calibrated=false,calibrating=false,fault=false,valid=false,loan=false,alerted=false;
    float baseline=0,raw=0,filtered=0,values[5]={},calValues[20]={};
    int count=0,next=0,bad=0,calCount=0;
    uint32_t candidateAt=0,loanAt=0,calAt=0,reminder=10000,eventSeq=0,evicted=0;
    Event events[32]={};int head=0,size=0;
    const char* calResult="IDLE";
    static float median(float* a,int n) {float b[20];for(int i=0;i<n;i++)b[i]=a[i];for(int i=1;i<n;i++){float v=b[i];int j=i;while(j&&b[j-1]>v){b[j]=b[j-1];--j;}b[j]=v;}return b[n/2];}
    void emit(const char* kind,uint32_t now,uint32_t duration=0){if(size==32){head=(head+1)%32;size--;evicted++;}events[(head+size)%32]={++eventSeq,now,duration,kind};size++;}
    void ack(uint32_t seq){if(size&&events[head].seq==seq){head=(head+1)%32;size--;}}
    void resetWindow(){count=next=0;candidate=UNKNOWN;}
    bool beginBaseline(uint32_t now){if(calibrating)return false;calibrating=true;calAt=now;calCount=0;calResult="COLLECTING";resetWindow();return true;}
    bool setReminder(uint32_t seconds){if(seconds<5||seconds>3600)return false;reminder=seconds*1000;return true;}
    const char* status()const {if(calibrating)return "CALIBRATING";if(fault)return "SENSOR_ERROR";if(!calibrated)return "NEED_BASELINE";if(!valid||place==UNKNOWN||candidate!=place)return "SETTLING";if(place==PRESENT)return "PRESENT";return alerted?"OVERDUE":"EMPTY";}
    void sample(float cm,bool ok,uint32_t now){
        valid=ok&&isfinite(cm)&&cm>=2&&cm<=400;raw=valid?cm:0;
        if(calibrating&&uint32_t(now-calAt)>=10000){calibrating=false;calResult="TIMEOUT";calCount=0;resetWindow();}
        if(!valid){
            resetWindow();calCount=0;
            if(bad<5)bad++;
            if(bad>=5&&!fault){fault=true;emit("SENSOR_ERROR",now);if(loan)emit("INTERRUPTED",now,uint32_t(now-loanAt));loan=alerted=false;place=UNKNOWN;}
            return;
        }
        bad=0;
        if(fault){fault=false;emit("RECOVERED",now);place=UNKNOWN;resetWindow();}
        if(calibrating){
            calValues[calCount++]=cm;
            if(calCount==20){
                float lo=calValues[0],hi=lo;for(int i=1;i<20;i++){if(calValues[i]<lo)lo=calValues[i];if(calValues[i]>hi)hi=calValues[i];}
                if(hi-lo<=2){
                    float base=median(calValues,20);
                    if(base<10||base>100){calResult="BASELINE_RANGE";calibrating=false;calCount=0;return;}
                    if(loan)emit("INTERRUPTED",now,uint32_t(now-loanAt));
                    baseline=base;calibrated=true;calibrating=false;calResult="COMPLETE";place=UNKNOWN;loan=alerted=false;resetWindow();emit("BASELINE",now);
                }else{for(int i=0;i<19;i++)calValues[i]=calValues[i+1];calCount=19;calResult="WAIT_STABLE";}
            }
            return;
        }
        values[next]=cm;next=(next+1)%5;if(count<5)count++;
        if(count<5)return;
        filtered=median(values,5);
        if(!calibrated)return;
        // Distinct thresholds leave a deadband, preventing rapid toggling.
        Place observed=filtered<=baseline-5?PRESENT:fabs(filtered-baseline)<=2?EMPTY:UNKNOWN;
        if(observed==UNKNOWN){candidate=UNKNOWN;return;}
        if(candidate!=observed){candidate=observed;candidateAt=now;return;}
        if(uint32_t(now-candidateAt)<1500)return;
        if(place!=observed){
            Place old=place;place=observed;
            if(old==UNKNOWN)emit(place==PRESENT?"INITIAL_PRESENT":"INITIAL_EMPTY",now);
            else if(place==EMPTY){loan=true;alerted=false;loanAt=now;emit("TAKEN",now);}
            else{if(loan)emit("RETURNED",now,uint32_t(now-loanAt));loan=alerted=false;}
        }
        if(place==EMPTY&&loan&&!alerted&&uint32_t(now-loanAt)>=reminder){alerted=true;emit("OVERDUE",now,uint32_t(now-loanAt));}
    }
};
}
