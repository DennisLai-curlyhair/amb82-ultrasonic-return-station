#include "StationCore.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
using namespace station;
static uint32_t now=0;
void feed(Core& c,float cm,int n=1,bool ok=true){for(int i=0;i<n;i++){now+=100;c.sample(cm,ok,now);}}
int total(Core& c,const char* kind){int n=0;for(int i=0;i<c.size;i++)if(!strcmp(c.events[(c.head+i)%32].kind,kind))n++;return n;}
void base(Core& c){c.beginBaseline(now);feed(c,30,20);assert(c.calibrated&&c.baseline==30);feed(c,30,25);}
int main(){
 Core c;base(c);assert(c.place==Core::EMPTY&&total(c,"TAKEN")==0);assert(total(c,"INITIAL_EMPTY")==1);
 feed(c,20,25);assert(c.place==Core::PRESENT);feed(c,20,600);assert(total(c,"RETURNED")==0);
 feed(c,30,25);assert(total(c,"TAKEN")==1&&c.loan);feed(c,30,110);assert(total(c,"OVERDUE")==1);feed(c,30,110);assert(total(c,"OVERDUE")==1);
 feed(c,20,25);assert(total(c,"RETURNED")==1&&!c.loan);
 Core waves;base(waves);for(int i=0;i<20;i++){feed(waves,15,4);feed(waves,30,25);}assert(total(waves,"TAKEN")==0&&waves.place==Core::EMPTY);
 Core invalid;base(invalid);feed(invalid,20,25);feed(invalid,0,6,false);assert(invalid.fault&&total(invalid,"TAKEN")==0);feed(invalid,30,25);assert(total(invalid,"TAKEN")==0&&total(invalid,"RECOVERED")==1);
 Core gap;base(gap);feed(gap,20,25);feed(gap,30,25);assert(gap.loan);feed(gap,0,5,false);assert(!gap.loan&&total(gap,"INTERRUPTED")==1);feed(gap,20,25);assert(total(gap,"RETURNED")==0);
 Core noisy;noisy.beginBaseline(now);for(int i=0;i<110;i++)feed(noisy,i%2?30:50);assert(!noisy.calibrated&&!noisy.calibrating&&!strcmp(noisy.calResult,"TIMEOUT"));
 Core badRange;badRange.beginBaseline(now);feed(badRange,5,20);assert(!badRange.calibrated&&!strcmp(badRange.calResult,"BASELINE_RANGE"));
 Core rollover;now=0xfffff000;base(rollover);feed(rollover,20,25);feed(rollover,30,25);feed(rollover,30,110);assert(total(rollover,"TAKEN")==1&&total(rollover,"OVERDUE")==1);
 Core cache;for(int i=0;i<40;i++)cache.emit("TAKEN",i);assert(cache.size==32&&cache.evicted==8);cache.ack(1);assert(cache.size==32);cache.ack(9);assert(cache.size==31);
 assert(!cache.setReminder(4)&&!cache.setReminder(3601)&&cache.setReminder(10));
 puts("PASS: baseline, take/return, no duplicate, timeout alert, brief occlusion, echo failure, recovery, interrupted visits, calibration noise/range, millis rollover, replay buffer");
}
