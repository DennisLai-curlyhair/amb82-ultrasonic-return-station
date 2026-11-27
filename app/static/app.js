const $=id=>document.getElementById(id);
const names={CALIBRATING:'正在設定空位',SENSOR_ERROR:'感測器讀取異常',NEED_BASELINE:'請先設定空位',SETTLING:'等待穩定確認',PRESENT:'物品在位',EMPTY:'放置區空著',OVERDUE:'物品尚未放回'};
const events={INITIAL_EMPTY:'確認起始狀態：空位',INITIAL_PRESENT:'確認起始狀態：在位',TAKEN:'已取走',RETURNED:'已放回',OVERDUE:'超過提醒時間',BASELINE:'空位設定完成',SENSOR_ERROR:'感測器讀取異常',RECOVERED:'感測器恢復',INTERRUPTED:'此段計時中斷，結果不確定'};
let latest=null,points=[],lastKey='',boot='',busy=false,requesting=false,lastResponse=0;
const today=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());$('date').value=today;
const distance=v=>Number.isFinite(v)?v.toFixed(1)+' cm':'—';
function render(d){
 latest=d;const s=d.state,valid=d.fresh&&s;
 $('connection').textContent=valid?'開發板已連線 · '+d.port:'未連線／資料已過期';
 $('status').textContent=valid?(names[s.status]||s.status):'等待有效資料';
 $('raw').textContent=valid?distance(s.raw_cm):'—';$('filtered').textContent=valid?distance(s.filtered_cm):'—';
 $('baseline').textContent=valid?distance(s.baseline_cm):'—';$('duration').textContent=valid&&s.loan_ms!==null?(s.loan_ms/1000).toFixed(1)+' 秒':'—';
 $('detail').textContent=!valid?'連線中斷期間不猜測借還結果。':s.status==='EMPTY'&&s.loan_ms===null?'目前沒有進行中的借還計時。':s.status==='OVERDUE'?'請確認物品是否需要放回。':'只在穩定切換時記錄一次；快速經過不立即算取放。';
 const reasons={COLLECTING:'收集讀值',WAIT_STABLE:'距離仍在波動，等待穩定',COMPLETE:'空位設定完成',TIMEOUT:'10 秒內未取得穩定距離，請固定支架再試',BASELINE_RANGE:'空位距離需在 10–100 cm'};
 $('calibration').textContent=valid?(reasons[s.cal_result]||'請先清空放置區')+(s.status==='CALIBRATING'?' · '+s.cal_progress+'/20 筆':''):'等待開發板';
 $('diagnostics').textContent=(d.error||'')+(valid?' · 待保存事件 '+s.pending_events+' · 快取覆寫累計 '+s.evicted_events:'');
 $('baselineButton').disabled=!valid||busy||s.status==='CALIBRATING';$('reminderButton').disabled=!valid||busy;
 if(valid&&boot!==s.boot){boot=s.boot;points=[];lastKey='';$('seconds').value=s.reminder_s;}
 const key=valid?s.boot+':'+s.ms:'';
 if(!valid){points=[];lastKey='';}
 else if(key!==lastKey){points.push(Number.isFinite(s.raw_cm)?s.raw_cm:null);if(points.length>80)points.shift();lastKey=key;}
 const ctx=$('trend').getContext('2d');ctx.clearRect(0,0,900,200);ctx.strokeStyle='#aff5b6';ctx.lineWidth=3;let drawing=false;
 const values=points.filter(Number.isFinite),max=Math.max(40,...values);ctx.beginPath();
 points.forEach((v,i)=>{if(v===null){drawing=false;return;}const x=8+i*884/79,y=190-v/max*180;if(drawing)ctx.lineTo(x,y);else ctx.moveTo(x,y);drawing=true;});ctx.stroke();
 $('trendLabel').textContent=valid?'最近 '+points.length+' 筆原始距離回報 · 縱軸 0–'+max.toFixed(0)+' cm（自動縮放）':'尚無有效回報';
}
async function poll(){if(requesting)return;requesting=true;try{const r=await fetch('/api/status',{signal:AbortSignal.timeout(2500)});if(!r.ok)throw Error('狀態讀取失敗');render(await r.json());lastResponse=Date.now();}catch(e){render({fresh:false,error:e.message});}finally{requesting=false;}}
async function history(){try{const r=await fetch('/api/history?date='+encodeURIComponent($('date').value),{signal:AbortSignal.timeout(2500)});if(!r.ok)throw Error('紀錄讀取失敗');const d=await r.json();$('counts').textContent=`取走 ${d.taken} 次 · 放回 ${d.returned} 次 · 逾時提醒 ${d.overdue} 次`;const body=$('events');body.replaceChildren();for(const e of d.events){const tr=document.createElement('tr');for(const text of [e.received.replace('T',' ').replace('+08:00',''),events[e.kind]||e.kind,['RETURNED','OVERDUE','INTERRUPTED'].includes(e.kind)?(e.duration_ms/1000).toFixed(1)+' 秒':'—']){const td=document.createElement('td');td.textContent=text;tr.append(td);}body.append(tr);}$('gaps').replaceChildren();for(const e of d.gaps){const li=document.createElement('li');li.textContent=e.at+' '+e.reason;$('gaps').append(li);}}catch(e){$('counts').textContent='無法讀取歷史紀錄：'+e.message;}}
async function action(kind){if(!latest?.fresh||busy)return;if(kind==='baseline'&&!confirm('確認放置區已清空，感測器固定且正對桌面？重新設定會結束目前追蹤段。'))return;
 const body={action:kind,boot:latest.state.boot,confirm_empty:kind==='baseline'};if(kind==='reminder'){body.seconds=Number($('seconds').value);if(!Number.isInteger(body.seconds)||body.seconds<5||body.seconds>3600){$('message').textContent='請輸入 5–3600 的整數秒數';return;}}
 busy=true;render(latest);$('message').textContent='等待開發板回覆…';try{const r=await fetch('/api/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(3500)});const d=await r.json();if(!r.ok)throw Error(d.error);$('message').textContent=d.ack.result==='ACCEPTED'?'已開始收集空位距離，請等「空位設定完成」。':'提醒時間已套用';}catch(e){$('message').textContent=e.message;}finally{busy=false;poll();}}
$('baselineButton').onclick=()=>action('baseline');$('reminderButton').onclick=()=>action('reminder');$('date').onchange=history;
setInterval(poll,300);setInterval(history,3000);setInterval(()=>{if(lastResponse&&Date.now()-lastResponse>3000)render({fresh:false,error:'網頁服務未回應'});},500);poll();history();
