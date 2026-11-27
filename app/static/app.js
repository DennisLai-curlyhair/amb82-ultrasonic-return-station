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
 const base=valid?s.baseline_cm:null;
 const reason=valid?(s.decision_reason||(!Number.isFinite(s.raw_cm)?'MISSING_SAMPLE':Number.isFinite(base)&&Number.isFinite(s.filtered_cm)?s.filtered_cm>base+2?'BEYOND_BASELINE':s.filtered_cm>base-5&&s.filtered_cm<base-2?'DEADBAND':'LEGACY':'NEED_BASELINE')):'';
 const explanations={NO_ECHO:'連續回波不足；不會把無回波當成取走。請檢查反射面與模組。',RECOVERING:'正在確認回波恢復；偶爾收到一筆資料還不算恢復。',MISSING_SAMPLE:'這一筆沒有有效回波；先等下一筆，不新增取放紀錄。',COLLECTING:'正在收集最近 12 筆讀值，通常約 1.2 秒。',BEYOND_BASELINE:'距離超過空位基準太多。請確認固定桌面／背板仍在原位；位置改動後需重設空位。',DEADBAND:'物體尚未進入在位範圍。讓盒頂更靠近感測器，並查看下方門檻。',LOW_CONSENSUS:'近幾筆距離仍不一致。固定盒子與感測器，等待至少 9 筆支持同一狀態。',TRANSIENT:'這筆讀值與多數讀值不同，暫不切換狀態。',NEED_BASELINE:'清空放置區並設定空位距離；設定時請移開雙手。',LEGACY:'目前仍是舊版韌體：漏一筆回波就重算等待時間。新版韌體需重新燒錄。'};
 const confirmed=valid&&s.status==='SETTLING'&&['PRESENT','EMPTY'].includes(s.confirmed_place)?' 上次確認：'+(s.confirmed_place==='PRESENT'?'物品在位。':'空位。'):'';
 $('detail').textContent=!valid?'連線中斷期間不猜測借還結果。':explanations[reason]?explanations[reason]+confirmed:s.status==='EMPTY'&&s.loan_ms===null?'先放入盒子並等「物品在位」，再取走，才會開始借還計時。':s.status==='OVERDUE'?'已超過提醒時間，請確認物品是否放回。':'只有確認狀態切換時才記錄一次。';
 $('thresholds').textContent=Number.isFinite(base)?`判斷門檻：在位 ≤ ${(base-5).toFixed(1)} cm；空位 ${(base-2).toFixed(1)}–${(base+2).toFixed(1)} cm。`:'尚未設定空位基準。';
 $('evidence').textContent=!valid?'':Number.isInteger(s.required_votes)?`最近 ${s.window_samples}/12 筆：有效 ${s.valid_samples} 筆；支持在位 ${s.present_votes}／空位 ${s.empty_votes}（需 ${s.required_votes} 筆）。`:'新版網頁已就緒；目前板端尚未提供判斷票數。';
 if(valid&&s.status==='SETTLING'){$('status').textContent={MISSING_SAMPLE:'回波暫時不足',BEYOND_BASELINE:'反射面超出空位範圍',DEADBAND:'物體未進入在位範圍',LOW_CONSENSUS:'讀值不一致，確認中',COLLECTING:'正在收集判斷資料',TRANSIENT:'略過短暫波動'}[reason]||names.SETTLING;}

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
