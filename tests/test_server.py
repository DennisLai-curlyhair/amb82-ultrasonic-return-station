import sys,json,tempfile,unittest,threading,time,urllib.request,urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from server import Store,Bridge,handler,ThreadingHTTPServer,stamp
class FakeSerial:
 def __init__(self,b):self.b=b;self.lines=[]
 def write(self,data):
  line=data.decode().strip();self.lines.append(line)
  if line.startswith(('BASELINE ','REMINDER ')):
   ident=line.split()[1];self.b.ingest('@ACK '+json.dumps({'boot':'a'*32,'id':ident,'result':'ACCEPTED' if line.startswith('BASELINE') else 'COMPLETE'}))
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'events.sqlite3';self.store=Store(self.path);self.b=Bridge(self.store);self.b.serial=FakeSerial(self.b)
 def tearDown(self):self.store.db.close();self.tmp.cleanup()
 def state(self):
  self.b.ingest('@STATE '+json.dumps({'protocol':1,'boot':'a'*32,'ms':100,'status':'EMPTY','raw_cm':30,'filtered_cm':30,'baseline_cm':30}))
 def event(self,seq=1,kind='TAKEN'):return {'boot':'a'*32,'seq':seq,'ms':1000,'kind':kind,'duration_ms':0}
 def test_event_replay_persist_and_ack(self):
  line='@EVENT '+json.dumps(self.event());self.b.ingest(line);self.b.ingest(line)
  self.assertEqual(self.store.listing('all')['taken'],1);self.assertEqual(len(self.b.serial.lines),2)
  self.store.db.close();self.store=Store(self.path);self.assertEqual(self.store.listing('all')['total'],1)
 def test_bad_event_not_acknowledged(self):
  with self.assertRaises(ValueError):self.b.ingest('@EVENT '+json.dumps(self.event(kind='FAKE')))
  self.assertEqual(self.b.serial.lines,[])
 def test_freshness_and_no_fabricated_initial_state(self):
  self.assertFalse(self.b.snapshot()['fresh']);self.state();self.assertTrue(self.b.snapshot()['fresh']);self.b.last-=3;self.assertFalse(self.b.snapshot()['fresh'])
  self.assertEqual(self.store.listing('all')['total'],0)
 def test_confirm_and_command_ack(self):
  self.state()
  with self.assertRaises(ValueError):self.b.action({'action':'baseline','boot':'a'*32})
  self.assertEqual(self.b.action({'action':'baseline','boot':'a'*32,'confirm_empty':True})['result'],'ACCEPTED')
  self.assertEqual(self.b.action({'action':'reminder','boot':'a'*32,'seconds':10})['result'],'COMPLETE')
  for seconds in [True,1,3601,10.5]:
   with self.assertRaises(ValueError):self.b.action({'action':'reminder','boot':'a'*32,'seconds':seconds})
  with self.assertRaises(ValueError):self.b.action({'action':'baseline','boot':'b'*32,'confirm_empty':True})
 def test_dates_and_interrupted_not_a_return(self):
  self.store.event(self.event());self.store.event(self.event(2,'INTERRUPTED'));self.assertEqual(self.store.listing(stamp()[:10])['returned'],0);self.assertEqual(self.store.listing('2000-01-01')['total'],0)
 def test_invalid_distance_cannot_refresh(self):
  for v in [-1,0,401,float('nan'),True]:
   with self.assertRaises(ValueError):self.b.ingest('@STATE '+json.dumps({'boot':'a'*32,'protocol':1,'status':'EMPTY','raw_cm':v}))
  self.assertFalse(self.b.snapshot()['fresh'])
 def test_real_http_routes_origin_and_history(self):
  stop=threading.Event();http=ThreadingHTTPServer(('127.0.0.1',0),handler(self.b,stop));t=threading.Thread(target=http.serve_forever,daemon=True);t.start();base='http://127.0.0.1:'+str(http.server_port)
  try:
   for path in ['/','/app.js','/style.css','/api/status','/api/history?date=all']:
    with urllib.request.urlopen(base+path) as response:self.assertEqual(response.status,200)
   req=urllib.request.Request(base+'/api/action',data=b'{}',headers={'Content-Type':'application/json','Origin':'https://unrelated.example'},method='POST')
   with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req)
   self.assertEqual(e.exception.code,403)
   self.state();req=urllib.request.Request(base+'/api/action',data=json.dumps({'action':'reminder','boot':'a'*32,'seconds':10}).encode(),headers={'Content-Type':'application/json'},method='POST')
   with urllib.request.urlopen(req) as response:self.assertTrue(json.load(response)['ok'])
   self.store.event(self.event())
   with urllib.request.urlopen(base+'/api/history?date=all') as response:self.assertEqual(json.load(response)['taken'],1)
  finally:http.shutdown();http.server_close();t.join()
if __name__=='__main__':unittest.main()
