"""Headless browser checks with explicit synthetic packets; no hardware or production DB."""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[1];bin=root/'tests/bin';bin.mkdir(exist_ok=True)
html=(root/'app/static/index.html').read_text(encoding='utf-8')
for name in ('app.js','style.css'):html=html.replace('/'+name,(root/'app/static'/name).as_uri())
bootstrap=r'''<script>
window.fixture={connected:true,fresh:true,port:'TEST',state:{protocol:1,boot:'a'.repeat(32),ms:1,status:'NEED_BASELINE',raw_cm:30,filtered_cm:30,baseline_cm:null,reminder_s:10,loan_ms:null,cal_progress:0,cal_result:'IDLE',pending_events:0,evicted_events:0}};
window.writes=0;window.confirm=()=>false;
window.fetch=async(url,options)=>{if(options?.method==='POST'){window.writes++;return {ok:true,json:async()=>({ok:true,ack:{result:'ACCEPTED'}})};}return {ok:true,json:async()=>url.startsWith('/api/history')?{events:[],taken:0,returned:0,overdue:0,gaps:[]}:structuredClone(window.fixture)};};
</script>'''
checks=r'''<script>setTimeout(async()=>{const out=document.createElement('pre');out.id='test-result';document.body.append(out);const check=(x,msg)=>{if(!x)throw Error(msg);};try{
 render(fixture);check($('raw').textContent==='30.0 cm','raw before baseline');check($('baseline').textContent==='—','unknown baseline not zero');
 await action('baseline');check(writes===0,'cancel confirmation sends nothing');window.confirm=()=>true;await action('baseline');check(writes===1,'confirmed command');check($('message').textContent.includes('已開始'),'accepted is not completion');
 fixture.state.status='CALIBRATING';fixture.state.cal_progress=8;fixture.state.cal_result='COLLECTING';render(fixture);check($('calibration').textContent.includes('8/20'),'progress shown');check($('baselineButton').disabled,'busy baseline blocked');
 fixture.state.status='SENSOR_ERROR';fixture.state.raw_cm=null;fixture.state.filtered_cm=null;fixture.state.ms++;render(fixture);check($('raw').textContent==='—','invalid echo not zero');check($('status').textContent.includes('異常'),'sensor failure visible');
 fixture.fresh=false;render(fixture);check($('baselineButton').disabled&&$('reminderButton').disabled,'stale command block');check(points.length===0,'stale graph clear');
 fixture.fresh=true;fixture.state.status='EMPTY';fixture.state.raw_cm=30;fixture.state.ms++;render(fixture);render(fixture);check(points.length===1,'duplicate packet does not add graph sample');
 fixture.state.boot='b'.repeat(32);render(fixture);check(points.length===1,'boot clears history');
 fixture.state.status='SETTLING';fixture.state.baseline_cm=16.79;fixture.state.raw_cm=14;fixture.state.filtered_cm=14;render(fixture);
 check($('thresholds').textContent.includes('11.8'),'actual presence threshold visible');check($('status').textContent.includes('未進入'),'deadband explained on old firmware');
 fixture.state.decision_reason='LOW_CONSENSUS';fixture.state.window_samples=12;fixture.state.valid_samples=9;fixture.state.present_votes=6;fixture.state.empty_votes=3;fixture.state.required_votes=9;fixture.state.confirmed_place='EMPTY';render(fixture);
 check($('evidence').textContent.includes('有效 9'),'vote quality visible');check($('detail').textContent.includes('上次確認'),'pending state does not hide previous confirmed state');
 fixture.state.decision_reason='BEYOND_BASELINE';render(fixture);check($('status').textContent.includes('超出'),'backplane mismatch explained');
 fixture.fresh=false;render(fixture);check($('evidence').textContent==='','stale vote data cleared');
 out.textContent='PASS: raw, calibration confirmation/progress, invalid echo, stale, plot replay and reboot';
}catch(e){out.textContent='FAIL: '+e.stack;}},500);</script>'''
html=html.replace('<script src=',bootstrap+'<script src=',1).replace('</body>',checks+'</body>');page=bin/'dashboard-test.html';page.write_text(html,encoding='utf-8')
chrome=Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe')
if not chrome.exists():raise SystemExit('Chrome not installed; install it or adapt executable path')
with tempfile.TemporaryDirectory(prefix='return-station-chrome-') as profile:
 args=[str(chrome),'--headless=new','--disable-gpu','--no-first-run','--allow-file-access-from-files','--window-size=1400,1000','--virtual-time-budget=2000','--dump-dom','--user-data-dir='+profile,page.as_uri()]
 result=subprocess.run(args,capture_output=True,timeout=40,creationflags=subprocess.CREATE_NO_WINDOW)
 dom=result.stdout.decode('utf-8',errors='replace');(bin/'dashboard-result.html').write_text(dom,encoding='utf-8')
 assert '<pre id="test-result">PASS:' in dom,dom[-3000:]
 print('PASS: headless dashboard controls, truthful measurements, stale and reset behavior')
