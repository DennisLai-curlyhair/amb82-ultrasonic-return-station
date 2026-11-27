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
 // Regression: one dropped echo every four samples used to reset all progress forever.
 Core intermittent;base(intermittent);
 for(int i=0;i<48;i++)feed(intermittent,20,1,i%4!=0);
 assert(intermittent.place==Core::PRESENT&&!intermittent.fault);
 for(int i=0;i<48;i++)feed(intermittent,30,1,i%4!=0);
 assert(total(intermittent,"TAKEN")==1&&intermittent.loan);
 for(int i=0;i<48;i++)feed(intermittent,20,1,i%4!=0);
 assert(total(intermittent,"RETURNED")==1);
 // Three far outliers in each 12 samples cannot erase a supported transition.
 Core spikes;base(spikes);for(int i=0;i<36;i++)feed(spikes,i%4==0?153:20);
 assert(spikes.place==Core::PRESENT);
 // No consensus, stale windows or random recovery echoes may manufacture visits.
 Core mixed;base(mixed);for(int i=0;i<60;i++)feed(mixed,i%2?20:30);
 assert(mixed.place==Core::EMPTY&&total(mixed,"TAKEN")==0&&!strcmp(mixed.reason(),"LOW_CONSENSUS"));
 Core sparse;base(sparse);feed(sparse,20,25);for(int i=0;i<40;i++)feed(sparse,30,1,i%4==0);
 assert(sparse.fault&&total(sparse,"TAKEN")==0&&total(sparse,"RECOVERED")==0);
 feed(sparse,30,25);assert(!sparse.fault&&total(sparse,"RECOVERED")==1&&total(sparse,"TAKEN")==0);
 // A pending loan must still time out while valid but ambiguous distances occur.
 Core timer;base(timer);feed(timer,20,25);feed(timer,30,25);feed(timer,27,110);assert(total(timer,"OVERDUE")==1);
 Core bounds;base(bounds);feed(bounds,27,20);assert(!strcmp(bounds.reason(),"DEADBAND"));feed(bounds,100,20);assert(!strcmp(bounds.reason(),"BEYOND_BASELINE"));
 Core cache;for(int i=0;i<40;i++)cache.emit("TAKEN",i);assert(cache.size==32&&cache.evicted==8);cache.ack(1);assert(cache.size==32);cache.ack(9);assert(cache.size==31);
 assert(!cache.setReminder(4)&&!cache.setReminder(3601)&&cache.setReminder(10));
 puts("PASS: dropout consensus, outliers, sparse echoes, ambiguous timer, diagnostics, baseline, take/return, no duplicate, timeout alert, brief occlusion, echo failure, recovery, interrupted visits, calibration noise/range, millis rollover, replay buffer");
}
