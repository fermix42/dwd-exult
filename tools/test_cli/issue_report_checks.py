"""Qualify report capture through the existing disposable native CLI Driver.

Read-only same-mod save copy, disclosed entrance setup and real walking prepare
UI contexts. No campaign qualification is claimed. Raw reports stay private.
"""
import argparse, json, pathlib, shutil
from driver import Driver, BASE
from partition_save_checks import archive_files
P = pathlib.Path
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--run', required=True)
ap.add_argument('--owner-save', type=P, required=True)
args = ap.parse_args()
if not args.run or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in args.run):
    ap.error('A fresh safe run name is required')
root = BASE/'fixtures'/args.run
root.mkdir(parents=True, exist_ok=False)
source=args.owner_save;f=BASE/'runs'/(args.run+'-input');f.mkdir();(f/'.exult-test-run').write_text('Disposable report UI qualification');gd=f/'gamedat';gd.mkdir()
for n,b in archive_files(source.read_bytes()).items():p=gd/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
report={'checks':[],'sessions':{}};d=None;events=None
def do(cmd,**kw):
 z=d.execute({'cmd':cmd,**kw});events.append({'cmd':cmd,'args':kw,'result':z});return z
def key(n):return d.raw('key',n,0)
def check(name,ok):
 d.assertions+=1;d.failures+=not ok;report['checks'].append({'name':name,'pass':bool(ok)});print('CHECK',name,bool(ok),flush=True);assert ok,name
def flags():
 z=do('inspect_global_flags',offset=0,limit=256);return z['values']+sum([do('inspect_global_flags',offset=i,limit=256)['values']for i in range(256,z['total'],256)],[])
def start(tag,**kw):
 global d,events,rp
 d=Driver();events=[];report['sessions'][tag]={'events':events};d.init({'game':'si','mod':'sirnative01','run':args.run+'-'+tag,'gamedat_fixture':str(gd),**kw});shutil.copyfile(source,P(d.state()['save_path'])/'exult09si.sav');do('load',slot=9);rp=BASE/('runs/'+args.run+'-'+tag+'/reports')
def finish(tag):report['sessions'][tag]['cleanup']=d.close()
def records():return sorted(rp.glob('*/issue.json'))
def open_report(code=0x40000045):
 key(code);do('wait',timeout=.1);check('report owns modal input',d.state()['input_owner']=='modal');check('native report checkmark available',len(do('controls')['controls'])==1)
def send(note):do('type_text',text=note);key(13);do('wait',timeout=.15)
try:
 start('main-g');do('teleport',map=0,x=792,y=787,z=0,activate_eggs=False);initialflags=flags();initial=d.state();open_report();paused=d.state();do('wait',timeout=1);check('report pauses game clock and position',all(d.state()[k]==paused[k]for k in('x','y','z','map','game_time_tick','clock_phase')));do('screenshot',full=True);shutil.copyfile(BASE/'runs'/(args.run+'-main-g')/'screenshot.png',root/'qualified-prompt.png');send('Cliff cap missing: "east end" \\ seam.');check('one report committed',len(records())==1);first=json.loads(records()[0].read_text(encoding='utf-8'));check('captured location exact',first['avatar']=={'map':0,'x':792,'y':787,'z':0});check('game and mod identified',first['game']=='si'and first['mod']=='sirnative01');check('screenshot valid PNG', (records()[0].parent/first['screenshot']).read_bytes().startswith(b'\x89PNG\r\n\x1a\n'));check('captured view and camera context',first['view']['map']==0 and first['camera']['npc']==0 and first['camera']['x']==792);check('version and clock recorded','Exult version'in first['engine']and isinstance(first['game_time_minutes'],int));check('quotes and slash stored correctly',first['description']=='Cliff cap missing: "east end" \\ seam.');check('reporting leaves quest flags unchanged',flags()==initialflags)
 open_report();send('Second report: iceberg hole.');check('multiple report IDs retained',len(records())==2 and json.loads(records()[0].read_text(encoding='utf-8'))['id']!=json.loads(records()[1].read_text(encoding='utf-8'))['id']);oldfiles={str(p):p.read_bytes()for p in rp.rglob('*')if p.is_file()};open_report();key(13);do('wait',timeout=.1);check('empty note stays open',d.state()['input_owner']=='modal'and len(records())==2);key(27);do('wait',timeout=.15);check('cancel returns gameplay',d.state()['input_owner']=='gameplay');check('cancel removes draft and preserves reports',oldfiles=={str(p):p.read_bytes()for p in rp.rglob('*')if p.is_file()})
 do('teleport',map=1,x=1000,y=1000,z=0,activate_eggs=False);open_report();send('Map01 café context test.');last=json.loads(records()[-1].read_text(encoding='utf-8'));check('Map01 recorded rather than assumed Map00',last['avatar']['map']==last['view']['map']==last['camera']['map']==1)
 # Native party conversation supplies an owned-input context. F12 must return to it unchanged.
 do('teleport',map=0,x=990,y=632,z=0,activate_eggs=False);do('move_to',x=990,y=624,z=0,timeout=10);do('run_until',until={'x':990,'y':624,'z':0,'moving':False},timeout=10);actors=do('find_actors',radius=12,limit=20)['objects'];shamino=next(o for o in actors if o.get('npc')in(1,2)and o['hit_test_target']);do('interact_object',ref=shamino['ref']);do('run_until',until={'input':1},timeout=8);talk=d.state();print('TALK',talk['input_owner'],talk['choices'],flush=True);check('actual original conversation active',talk['input_owner']in('acknowledgement','answer_menu'));open_report();send('Dialogue report without advancing speech.');after=d.state();check('report returns original dialogue ownership',after['input_owner']==talk['input_owner']);check('original dialogue choices preserved',after['choices']==talk['choices'])
 for _ in range(30):
  st=d.state()
  if st['input_owner']=='gameplay':break
  if st['input_owner']=='answer_menu':
   print('EXIT CHOICES',st['choices'],flush=True)
   exitword=next((v for wanted in('bye','goodbye')for v in st['choices']if v.lower()==wanted),None)
   assert exitword is not None,'No supported conversation exit'
   do('choose',text=exitword)
  else:do('continue')
  do('wait',timeout=.15)
 check('native conversation exits normally',d.state()['input_owner']=='gameplay');finish('main-g')
 keys=f/'customkeys.txt';keys.write_text('F12 SCREENSHOT\nF11 REPORT_ISSUE\n');start('custom-g',keys_path=str(keys));key(0x40000045);do('wait',timeout=.2);check('existing custom F12 mapping preserved',d.state()['input_owner']=='gameplay'and not records());open_report(0x40000044);send('Remapped report key.');check('report action remappable',len(records())==1);finish('custom-g')
 report['completed']=True
finally:
 if d and d.p and d.p.poll()is None:report['aborted_cleanup']=d.close()
 (root/'qualification.json').write_text(json.dumps(report,indent=2))
