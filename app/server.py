"""Loopback dashboard and SQLite event archive. No camera or inference dependencies."""
import argparse,csv,io,json,math,re,sqlite3,threading,time,uuid,webbrowser
from datetime import datetime,timezone,timedelta
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parents[1]
TZ=timezone(timedelta(hours=8))
KINDS={'INITIAL_EMPTY','INITIAL_PRESENT','TAKEN','RETURNED','OVERDUE','BASELINE','SENSOR_ERROR','RECOVERED','INTERRUPTED'}
STATES={'CALIBRATING','SENSOR_ERROR','NEED_BASELINE','SETTLING','PRESENT','OVERDUE','EMPTY'}
def stamp():return datetime.now(TZ).isoformat(timespec='seconds')
class Store:
    def __init__(self,path):
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        self.lock=threading.RLock();self.db=sqlite3.connect(path,check_same_thread=False);self.db.row_factory=sqlite3.Row
        self.db.executescript('PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS events(boot TEXT,seq INTEGER,received TEXT,board_ms INTEGER,kind TEXT,duration_ms INTEGER,PRIMARY KEY(boot,seq)); CREATE TABLE IF NOT EXISTS gaps(at TEXT,reason TEXT);')
    def event(self,e):
        if not re.fullmatch('[0-9a-f]{32}',str(e.get('boot',''))) or e.get('kind') not in KINDS:raise ValueError('Invalid event')
        for k in ('seq','ms','duration_ms'):
            if type(e.get(k)) is not int or not 0<=e[k]<=4294967295:raise ValueError('Invalid counter')
        with self.lock,self.db:
            self.db.execute('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?)',(e['boot'],e['seq'],stamp(),e['ms'],e['kind'],e['duration_ms']))
    def gap(self,reason):
        with self.lock,self.db:self.db.execute('INSERT INTO gaps VALUES(?,?)',(stamp(),reason))
    def listing(self,date):
        if date!='all':datetime.strptime(date,'%Y-%m-%d')
        with self.lock:
            rows=[dict(r) for r in self.db.execute('SELECT * FROM events WHERE (?="all" OR substr(received,1,10)=?) ORDER BY received DESC,rowid DESC',(date,date))]
            gaps=[dict(r) for r in self.db.execute('SELECT * FROM gaps WHERE (?="all" OR substr(at,1,10)=?) ORDER BY rowid DESC LIMIT 30',(date,date))]
        return {'events':rows[:300],'total':len(rows),'taken':sum(r['kind']=='TAKEN' for r in rows),'returned':sum(r['kind']=='RETURNED' for r in rows),'overdue':sum(r['kind']=='OVERDUE' for r in rows),'gaps':gaps}
class Bridge:
    def __init__(self,store):
        self.store=store;self.lock=threading.RLock();self.write_lock=threading.Lock();self.serial=None;self.state=None;self.last=0;self.pending={};self.error='尚未連線';self.port='';self.stopping=threading.Event();self.last_boot=None
    def snapshot(self):
        with self.lock:return {'connected':self.serial is not None,'fresh':self.serial is not None and time.monotonic()-self.last<2,'age_s':round(time.monotonic()-self.last,1) if self.last else None,'state':self.state,'error':self.error,'port':self.port}
    def write(self,line):
        with self.write_lock:
            if self.serial is None:raise ValueError('開發板尚未連線')
            self.serial.write((line+'\n').encode('ascii'))
    def ingest(self,line):
        if not line.startswith(('@STATE ','@EVENT ','@ACK ')):return
        tag,payload=line.split(' ',1);d=json.loads(payload)
        if not re.fullmatch('[0-9a-f]{32}',str(d.get('boot',''))):raise ValueError('Invalid boot')
        if tag=='@STATE':
            if d.get('protocol')!=1 or d.get('status') not in STATES:raise ValueError('Invalid state')
            for k in ('raw_cm','filtered_cm','baseline_cm'):
                v=d.get(k)
                if v is not None and (type(v) not in (float,int) or not math.isfinite(v) or not 2<=v<=400):raise ValueError('Invalid distance')
            with self.lock:
                if self.last_boot and self.last_boot!=d['boot']:self.store.gap('BOARD_RESTART: 空位基準需重新設定；無法補回斷電期間事件')
                self.last_boot=d['boot'];self.state=d;self.last=time.monotonic();self.error=''
        elif tag=='@EVENT':
            self.store.event(d) # ACK only after commit: replay cannot duplicate event counts.
            self.write('EVENT_ACK '+d['boot']+' '+str(d['seq']))
        elif tag=='@ACK':
            with self.lock:
                pending=self.pending.get(d.get('id'))
                if pending and pending['boot']==d['boot']:pending['reply']=d;pending['ready'].set()
    def action(self,d):
        action=d.get('action');s=self.snapshot()
        if not s['fresh'] or not s['state']:raise ValueError('資料未連線或已過期，無法操作')
        if d.get('boot')!=s['state']['boot']:raise ValueError('開發板已重啟，請重新整理狀態')
        if action=='baseline':
            if d.get('confirm_empty') is not True:raise ValueError('請確認放置區已清空')
            command='BASELINE'
        elif action=='reminder':
            seconds=d.get('seconds')
            if type(seconds) is not int or not 5<=seconds<=3600:raise ValueError('提醒秒數須為 5–3600 的整數')
            command='REMINDER'
        else:raise ValueError('不支援的操作')
        ident=uuid.uuid4().hex;pending={'boot':s['state']['boot'],'ready':threading.Event()}
        with self.lock:
            if len(self.pending)>=4:raise ValueError('操作忙碌中')
            self.pending[ident]=pending
        try:
            self.write(command+' '+ident+(' '+str(seconds) if action=='reminder' else ''))
            if not pending['ready'].wait(2):raise ValueError('回覆未確認，請看最新狀態；不會自動重送')
            reply=pending['reply']
            if reply.get('result') not in ('ACCEPTED','COMPLETE'):raise ValueError('板端拒絕操作：'+str(reply.get('result')))
            return reply
        finally:
            with self.lock:self.pending.pop(ident,None)
    def run(self,port):
        import serial
        from serial.tools import list_ports
        connected_once=False
        while not self.stopping.is_set():
            device=None
            try:
                chosen=port
                if port=='auto':
                    ports=[p.device for p in list_ports.comports() if p.device!='COM1']
                    if len(ports)!=1:raise ValueError('未找到唯一序列埠，請指定 -SerialPort COMx；可用：'+', '.join(ports))
                    chosen=ports[0]
                device=serial.Serial(chosen,115200,timeout=.2,write_timeout=1)
                with self.lock:self.serial=device;self.port=chosen;self.last=0;self.error='等待開發板狀態'
                self.store.gap('CONNECTED '+chosen+('（重新連線，期間事件可能缺漏）' if connected_once else ''))
                connected_once=True;buffer=bytearray();stale_noted=False;opened=time.monotonic()
                while not self.stopping.is_set():
                    chunk=device.read(min(device.in_waiting or 1,4096));buffer.extend(chunk)
                    if len(buffer)>16384:buffer.clear()
                    while b'\n' in buffer:
                        line,_,buffer=buffer.partition(b'\n')
                        try:self.ingest(line.decode('utf-8').strip())
                        except (ValueError,KeyError,TypeError) as e:
                            with self.lock:self.error='忽略無效封包：'+str(e)
                    reference=self.last or opened
                    if time.monotonic()-reference>2 and not stale_noted:self.store.gap('TELEMETRY_STALE: 暫停可信狀態顯示');stale_noted=True
                    elif time.monotonic()-reference<=2:stale_noted=False
            except Exception as e:
                with self.lock:self.error=str(e)
                if device:self.store.gap('DISCONNECTED: '+str(e))
            finally:
                with self.lock:self.serial=None;self.last=0
                if device:device.close()
            self.stopping.wait(2)

def handler(bridge,stop):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send(self,code,body,ctype='application/json; charset=utf-8'):
            if not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False).encode()
            self.send_response(code);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
        def do_GET(self):
            path=urlsplit(self.path);q=parse_qs(path.query)
            try:
                if path.path=='/api/status':return self.send(200,bridge.snapshot())
                if path.path=='/api/history':return self.send(200,bridge.store.listing(q.get('date',[datetime.now(TZ).date().isoformat()])[0]))
                routes={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','application/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
                if path.path in routes:
                    file,mime=routes[path.path];return self.send(200,(ROOT/'app/static'/file).read_bytes(),mime)
                return self.send(404,{'error':'Not found'})
            except (ValueError,KeyError) as e:self.send(400,{'error':str(e)})
        def do_POST(self):
            origin=self.headers.get('Origin')
            if origin and urlsplit(origin).netloc!=self.headers.get('Host'):return self.send(403,{'error':'Origin mismatch'})
            try:
                if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('JSON required')
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=2048:raise ValueError('Invalid body size')
                data=json.loads(self.rfile.read(length))
                if not isinstance(data,dict):raise ValueError('Object required')
                if self.path=='/api/action':return self.send(200,{'ok':True,'ack':bridge.action(data)})
                if self.path=='/api/stop':self.send(200,{'ok':True});stop.set();return
                return self.send(404,{'error':'Not found'})
            except (ValueError,TypeError,KeyError) as e:self.send(400,{'error':str(e)})
    return Handler

def main():
    p=argparse.ArgumentParser();p.add_argument('--serial',default='auto');p.add_argument('--port',type=int,default=8090);p.add_argument('--data',type=Path,default=ROOT/'data');p.add_argument('--offline',action='store_true');p.add_argument('--no-browser',action='store_true');a=p.parse_args()
    store=Store(a.data/'events.sqlite3');bridge=Bridge(store);stop=threading.Event()
    http=ThreadingHTTPServer(('127.0.0.1',a.port),handler(bridge,stop));http.timeout=.25;http.daemon_threads=True
    worker=None
    if not a.offline:worker=threading.Thread(target=bridge.run,args=(a.serial,),daemon=True);worker.start()
    print('智慧借還站 http://localhost:'+str(a.port),flush=True)
    if not a.no_browser:webbrowser.open('http://localhost:'+str(a.port))
    try:
        while not stop.is_set():http.handle_request()
    except KeyboardInterrupt:pass
    finally:
        bridge.stopping.set();http.server_close()
        if worker:worker.join(3)
        # Let process exit close SQLite after outstanding short handlers complete.
if __name__=='__main__':main()
