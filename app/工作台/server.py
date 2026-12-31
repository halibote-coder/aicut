from make import *
import account,diagnostics
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread,Lock
import secrets,webbrowser,traceback
from urllib.parse import urlparse
token=secrets.token_hex(24);tasks=W/'任务';tasks.mkdir(exist_ok=True)
port=18768;host=f'127.0.0.1:{port}'
lock=Lock()
jobs={}
def save(j):
 p=tasks/j['id']/'state.json';temp=p.with_suffix('.tmp');temp.write_text(json.dumps(j,ensure_ascii=False),encoding='utf8');temp.replace(p)
from threading import Condition
wake=Condition(lock)

def snapshot(folder,fs):
 return [[str(p.relative_to(folder)),p.stat().st_size,p.stat().st_mtime_ns] for p in fs]

def restore():
 for p in sorted(tasks.glob('*/state.json')):
  try:
   j=json.loads(p.read_text(encoding='utf8'))
   if not isinstance(j,dict) or j.get('id')!=p.parent.name or not re.fullmatch('[0-9a-f]{18}',j['id']):continue
   if type(j.get('pct'))!=int:continue
   if type(j.get('queuedAt'))!=int:j['queuedAt']=0
   if 0<=j['pct']<100 and not (j['pct']==0 and j['queuedAt'] and j.get('inputs')):
    j.update(pct=-1,msg='上次制作中断，请重新提交');save(j)
   jobs[j['id']]=j
  except (OSError,ValueError,TypeError):traceback.print_exc()

def pending():
 return sorted((j for j in jobs.values() if j['pct']==0),key=lambda j:j['queuedAt'])

def job_list():
 with lock:
  running=[j for j in jobs.values() if 0<j['pct']<100]
  past=sorted((j for j in jobs.values() if j['pct']<0 or j['pct']==100),
              key=lambda j:(j['id']!='sample',j['id'][:14],j.get('queuedAt',0),j['id']),reverse=True)
  return ([dict(j,position=0) for j in running]+
          [dict(j,position=i,msg=f'等待第 {i} 位 · 轮到本条时自动开始') for i,j in enumerate(pending(),1)]+
          [dict(j,position=0) for j in past])

def new_key():
 while True:
  key=time.strftime('%Y%m%d%H%M%S')+secrets.token_hex(2)
  if key not in jobs and not (tasks/key).exists():return key

def enqueue(j):
 j['reportOwner']=diagnostics.owner
 # Save all inputs before waking the single consumer. Caller holds lock.
 seq=max((x.get('queuedAt',0) for x in jobs.values()),default=0)
 j.update(pct=0,msg='等待制作',queuedAt=max(time.time_ns(),seq+1),profile='isolated-'+j['id'])
 save(j)
 jobs[j['id']]=j
 wake.notify()

def queue_action(action,key):
 with lock:
  src=jobs.get(key)
  if not src or key=='sample':raise ValueError('找不到任务')
  if action=='/cancel':
   if src['pct']!=0:raise ValueError('仅可取消等待中的任务')
   updated=dict(src,pct=-2,msg='已取消排队')
   save(updated);src.update(updated)
   return key
  if src['pct']!=-1 or not src.get('inputs'):raise ValueError('请使用原素材重新提交')
  if any(x.get('retryOf')==key and 0<=x['pct']<100 for x in jobs.values()):raise ValueError('已经重新排队')
  new=new_key()
  j={k:src[k] for k in ('title','taskNo','folder','parent','family','inputs','rememberCover','requestedMode') if k in src}
  j.update(id=new,retryOf=key,version=src.get('version',1))
  if 'requestedMode' in j:j['mode']=j['requestedMode']
  dest=tasks/new;dest.mkdir()
  shutil.copyfile(tasks/key/'要求.txt',dest/'要求.txt')
  if j.get('mode') in ('brand','reference','direct'):shutil.copyfile(tasks/key/'参考封面.jpg',dest/'参考封面.jpg')
  enqueue(j)
  return new

def consume():
 while True:
  with wake:
   wake.wait_for(lambda:any(j['pct']==0 for j in jobs.values()))
   j=pending()[0]
   j.update(pct=1,msg='正在核对排队素材')
  try:
   save(j)
   folder=Path(j['folder'])
   if not folder.is_dir() or snapshot(folder,files(folder))!=j['inputs']:
    raise ValueError('排队期间素材已移动或更改，请恢复原素材后重试，或重新提交')
   work(j,folder)
  except Exception as exc:
   diagnostics.record('fail','input',exc,j.get('reportOwner',''))
   # Failure writing a task log must not terminate the queue.
   with lock:
    j.update(pct=-1,msg=str(exc)[:140] if isinstance(exc,ValueError) else '素材或任务目录不可用，请检查后重试')
    try:save(j)
    except OSError:traceback.print_exc()
   try:(tasks/j['id']/'异常.log').write_text(traceback.format_exc(),encoding='utf8')
   except OSError:traceback.print_exc()

def work(j,folder):
 job=tasks/j['id']
 def report(n,msg):
  if n==24:
   state=json.loads((job/'state.json').read_text('utf8'))
   for k in ('profile','mode'):
    if k in state:j[k]=state[k]
  with lock:
   updated=dict(j,pct=n,msg=msg)
   save(updated);j.update(updated)
 try:
  v,z=make(folder,j['title'],job,report)
  try:
   from customer_memory import history
   history(job,(job/'要求.txt').read_text('utf8'),True)
  except Exception as err:
   diagnostics.record('error','memory',err,j.get('reportOwner',''))
   (job/'客户记忆保存失败.log').write_text(traceback.format_exc(),encoding='utf8')
  j.update(video=str(v),draft=str(z));report(100,'制作完成')
  diagnostics.record('ok','done',user=j.get('reportOwner',''))
 except Exception as exc:
  diagnostics.record('fail',diagnostics.stage(j['pct']),exc,j.get('reportOwner',''))
  (job/'异常.log').write_text(traceback.format_exc(),encoding='utf8')
  if getattr(exc,'returncode',0) in (3221225786,-1073741510):
   report(-1,'视频处理进程被中断，请重新制作。');return
  report(-1,str(exc)[:140] if type(exc)==ValueError else '处理失败，请检查素材、网络和磁盘空间。详情见任务日志。')

env_lock=Lock()
env_result={}
def cli_paths():
 home=Path.home()
 ch=Path(os.getenv('CODEX_HOME') or home/'.codex')
 local=Path(os.environ['LOCALAPPDATA'])
 yield os.getenv('AICUT_CODEX')
 yield ch/'bin/codex.exe'
 yield ch/'packages/standalone/current/bin/codex.exe'
 yield home/'.local/bin/codex.exe'
 import winreg
 try:
  with winreg.OpenKey(winreg.HKEY_CURRENT_USER,'Environment') as reg:
   userpath=winreg.QueryValueEx(reg,'Path')[0]
 except OSError:userpath=''
 for entry in (userpath+';'+os.getenv('PATH','')).split(';'):
  folder=Path(os.path.expandvars(entry.strip('" ')))
  if folder.is_absolute():
   yield folder/'codex.exe'
   yield folder/'codex.cmd'
 yield local/'Microsoft/WinGet/Links/codex.exe'
 yield Path(os.environ['APPDATA'])/'npm/codex.cmd'
 yield from sorted((local/'OpenAI/Codex/bin').glob('*/codex.exe'),key=lambda p:p.stat().st_mtime,reverse=True)

def cli_run(cmd,seconds):
 return sp.run(cmd,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=seconds,creationflags=sp.CREATE_NO_WINDOW,cwd=str(Path.home()))
def detect():
 broken=False
 for candidate in dict.fromkeys(cli_paths()):
  if not candidate:continue
  path=Path(candidate)
  if not path.is_absolute() or not path.is_file():continue
  broken=True
  try:
   v=cli_run([str(path),'--version'],10)
   match=re.search(rb'codex(?:-cli)?\s+([\d.]+)',v.stdout,re.I)
   if v.returncode or not match:continue
  except (OSError,sp.TimeoutExpired):continue
  os.environ['AICUT_CODEX']=str(path)
  label='Codex CLI '+match[1].decode()
  try:auth=cli_run([str(path),'login','status'],15)
  except (OSError,sp.TimeoutExpired):return dict(state='error',msg=label+' · 登录检测超时，请重试')
  if not auth.returncode:return dict(state='ready',msg=label+' · 已登录')
  if b'not logged in' in auth.stdout.lower():return dict(state='login',msg=label+' · 请登录')
  return dict(state='login',msg=label+' · 无法确认登录状态，请重新登录')
 return dict(state='broken' if broken else 'missing',msg='Codex CLI 无法运行，请修复安装' if broken else '尚未检测到 Codex CLI')

def install_cli(cmd):
 global env_result
 start=time.monotonic()
 def stage(n,msg):
  global env_result
  env_result=dict(state='pending',step=n,msg=msg,started=start)
 stage(1,'正在获取 OpenAI 官方安装程序')
 with sp.Popen(cmd,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW,cwd=str(Path.home())) as proc:
  def read_steps():
   for line in proc.stdout:
    if b'Downloading Codex CLI' in line:stage(3,'正在下载 Codex CLI')
    elif b'PATH updated' in line or b'already first on PATH' in line or b'PATH is already' in line:stage(4,'正在配置命令行环境')
    elif b'AICUT_SETUP_START' in line:stage(2,'正在识别系统并准备安装')
  reader=Thread(target=read_steps,daemon=True);reader.start()
  try:proc.wait(timeout=600)
  except sp.TimeoutExpired:
   proc.kill();proc.wait();reader.join(2);raise
  reader.join(2)
  stage(5,'正在验证 CLI 版本与登录状态')
  return proc

def environment(action):
 global env_result
 if action=='status' and env_result:
  result=env_result.copy()
  if 'started' in result:result['elapsed']=int(time.monotonic()-result.pop('started'))
  return result
 if not env_lock.acquire(False):return env_result if env_result.get('state')=='pending' else dict(state='pending',msg='正在检查 Codex 环境…')
 env_result=dict(state='pending',msg='正在检查 Codex 环境…')
 try:
  result=detect()
  if action=='install' and result['state'] in ('missing','broken'):
   env_result=dict(state='pending',msg='正在从 OpenAI 官方渠道安装，请保持窗口开启…')
   winget=Path(os.environ['LOCALAPPDATA'])/'Microsoft/WindowsApps/winget.exe'
   if not winget.is_file():raise RuntimeError('请先安装微软应用安装程序 WinGet')
   done=install_cli([str(winget),'install','--id','OpenAI.Codex','--exact','--source','winget','--scope','user','--disable-interactivity'])
   result=detect()
   if result['state'] in ('missing','broken'):
    result['msg']='安装未完成，请检查网络或系统安装权限后重试（退出码 '+str(done.returncode)+'）'
  elif action=='login' and result['state']=='login':
   env_result=dict(state='pending',msg='请在浏览器中完成 Codex 登录…')
   cli_run([os.environ['AICUT_CODEX'],'login'],240)
   result=detect()
  env_result=result
 except sp.TimeoutExpired:env_result=dict(state='error',msg='操作超时，请检查网络后重新检测')
 except OSError:env_result=dict(state='error',msg='无法运行程序，请检查 Windows 权限后重新检测')
 except Exception:env_result=dict(state='error',msg='检测未完成，请重新检测')
 finally:env_lock.release()
 return env_result

def pick_fonts():
 import tkinter as tk
 from tkinter import filedialog
 w=tk.Tk();w.withdraw();w.attributes('-topmost',True)
 try:return filedialog.askopenfilenames(parent=w,title='选择本地字体（可多选）',filetypes=[('字体文件','*.ttf *.otf *.ttc *.otc')])
 finally:w.destroy()

def pick():
 import tkinter as tk
 from tkinter import filedialog
 w=tk.Tk();w.withdraw();w.attributes('-topmost',True)
 try:return filedialog.askdirectory(parent=w,title='选择本机原素材文件夹')
 finally:w.destroy()
last=time.monotonic()
def idle():
 while True:
  time.sleep(2 if '--desktop' in sys.argv else 15)
  with lock:
   closed=False
   if '--desktop' in sys.argv:
    name=Path('desktop-session').read_text(encoding='utf8')
    if re.fullmatch(r'launch-\d+\.txt',name):closed=Path(name+'.closed').exists()
   if (closed or time.monotonic()-last>300) and not env_lock.locked() and not any(0<=j['pct']<100 for j in jobs.values()):
    break
 srv.shutdown()
class H(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def send(self,v,status=200,typ='application/json'):
  data=v if isinstance(v,bytes) else json.dumps(v,ensure_ascii=False).encode()
  self.send_response(status)
  if hasattr(self,'cookie'):self.send_header('Set-Cookie',self.cookie)
  self.send_header('Cache-Control','no-store');self.send_header('Content-Type',typ+';charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('X-Frame-Options','DENY');self.end_headers();self.wfile.write(data)
 def do_GET(self):
  global last
  last=time.monotonic()
  if self.headers.get('Host')!=host:return self.send_error(403)
  u=urlparse(self.path)
  if u.path=='/alive':return self.send({})
  signed=account.logged_in(self)
  if u.path in ('/','/register','/login'):return self.send((W/('index.html' if signed else 'login.html')).read_bytes().replace(b'__DIAG__',b'checked' if diagnostics.enabled() else b'').replace(b'__TOKEN__',token.encode()),200,'text/html')
  if not signed:
   if u.path=='/jobs':return self.send([])  # Legacy launcher health check
   return self.send({'error':'请先登录'},401)
  if u.path=='/font-preview':
   from fonts import preview
   from urllib.parse import parse_qs
   try:return self.send(preview(parse_qs(u.query)['id'][0]),200,'image/png')
   except Exception:return self.send_error(404)
  if u.path=='/session':return self.send({'ok':True})
  if u.path=='/jobs':
   items=job_list()
   return self.send([{**{k:j[k] for k in ['id','title','pct','msg','position']},'canRetry':j['pct']==-1 and bool(j.get('inputs')),'mode':j.get('mode','reference' if (tasks/j['id']/'参考封面.jpg').exists() else 'auto'),'hasVideo':Path(j.get('video','')).is_file(),'hasDraft':Path(j.get('draft','')).is_file(),'taskNo':j.get('taskNo',''),'version':j.get('version',1),'parent':j.get('parent',''),'reference':(tasks/j['id']/'参考封面.jpg').is_file(),'linked':bool(j.get('folder') and Path(j['folder']).is_dir()),'quality':(tasks/j['id']/'质量报告.txt').is_file(),'cover':(tasks/j['id']/'封面.jpg').is_file(),'ready':all(Path(j.get(k,'')).is_file() for k in ['video','draft'])} for j in items])
  try:
   _,key,kind=u.path.split('/')
   if key in jobs and kind=='quality':return self.send((tasks/key/'质量报告.txt').read_bytes(),200,'text/plain')
   if key in jobs and kind=='diagnostic' and jobs[key]['pct']<0:
    job=tasks/key
    files={f.name:f.stat().st_size for f in job.iterdir() if f.name in ['请求.txt','语音.json','人物候选.jpg','素材索引.jpg','决策.txt','events.jsonl','codex.log']}
    info=dict(id=key,version='__VERSION__',sizes=files,events=[])
    if (job/'任务诊断.json').exists():info['cli']=json.loads((job/'任务诊断.json').read_text(encoding='utf8'))
    if (job/'events.jsonl').exists():
     for line in (job/'events.jsonl').read_text(encoding='utf8',errors='ignore').splitlines():
      try:kindname=json.loads(line).get('type')
      except Exception:continue
      if kindname in ('thread.started','turn.started','turn.completed','turn.failed','error'):info['events'].append(kindname)
    msg=(job/'codex.log').read_text(encoding='utf8',errors='ignore') if (job/'codex.log').exists() else ''
    if msg and 'cli' not in info:info['hint']=classify_cli(msg,None)[0]
    data=json.dumps(info,ensure_ascii=False,indent=2).encode()
    self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Disposition',f'attachment; filename="diagnostic-{key}.json"');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
   if key not in jobs or kind not in ('video','draft','cover'):raise KeyError()
   path=tasks/key/'封面.jpg' if kind=='cover' else Path(jobs[key][kind]);size=path.stat().st_size
  except Exception:return self.send_error(404)
  start,end=0,size-1;rg=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
  if rg:start=int(rg[1]);end=min(end,int(rg[2] or end))
  if start>end:return self.send_error(416)
  self.send_response(206 if rg else 200);self.send_header('Cache-Control','no-store');self.send_header('Accept-Ranges','bytes')
  if rg:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
  ext='jpg' if kind=='cover' else 'mp4' if kind=='video' else 'zip'
  self.send_header('Content-Type','image/jpeg' if kind=='cover' else 'video/mp4' if kind=='video' else 'application/zip')
  if u.query=='download':self.send_header('Content-Disposition',f'attachment; filename="Yingzhi-{key}.{ext}"')
  self.send_header('Content-Length',str(end-start+1));self.end_headers()
  try:
   with path.open('rb') as f:
    f.seek(start)
    while start<=end:
     b=f.read(min(end-start+1,262144))
     if not b:break
     self.wfile.write(b);start+=len(b)
  except ConnectionError:pass
 def do_POST(self):
  if self.headers.get('Host')!=host or self.headers.get('X-Studio')!=token or self.headers.get('Origin')!='http://'+host:return self.send_error(403)
  try:
   data=json.loads(self.rfile.read(min(12000000,int(self.headers['Content-Length']))))
   if self.path in ('/register','/login','/logout'):return account.handle(self,data)
   if not account.logged_in(self):return self.send({'error':'请重新登录'},401)
   if self.path=='/feedback':return self.send({'ok':diagnostics.feedback(data.get('op'))})
   if self.path=='/diagnostics':
    diagnostics.configure(data.get('enabled') is True)
    return self.send({'ok':True})
   if self.path=='/ui-error':
    diagnostics.record('ui','page')
    return self.send({'ok':True})
   if self.path=='/fonts':
    from fonts import manage
    try:return self.send(manage(data.get('action','list'),data.get('values'),pick_fonts,data.get('mode'),data.get('preferred')))
    except OSError:raise ValueError('无法读写本机字体库，请检查文件权限和磁盘空间')
   if self.path=='/environment':
    action=data.get('action','check')
    if action not in ('check','install','login','status'):raise ValueError('未知操作')
    if action in ('install','login') and any(0<=x['pct']<100 for x in jobs.values()):raise ValueError('请等当前任务完成再操作')
    return self.send(environment(action))
   if self.path in ('/cancel','/retry'):
    return self.send({'id':queue_action(self.path,data.get('id',''))})
   if self.path=='/isolate':
    key=data.get('id','')
    with lock:
     if not re.fullmatch('[0-9a-f]{18}',key) or key not in jobs:raise ValueError('未找到作品')
     if any(0<=x['pct']<100 for x in jobs.values()):raise ValueError('请等制作结束')
     family=jobs[key].get('family') or key
     for k,x in jobs.items():
      if (x.get('family') or k)==family and (tasks/k/'客户识别.json').is_file():
       (tasks/k/'隔离记忆').touch()
    return self.send({})
   if self.path=='/trace':
    key=data.get('id','')
    if key not in jobs or not re.fullmatch('[0-9a-f]{18}',key):return self.send({})
    path=tasks/key
    def readfile(name):
     f=path/name
     return f.read_text(encoding='utf8',errors='replace') if f.is_file() else ''
    events={}
    for line in readfile('events.jsonl').splitlines():
     try:
      event=json.loads(line);events[event['type']]=event
     except (ValueError,KeyError):pass
    from customer_identity import record
    identity=record(path)
    isolated=(path/'隔离记忆').exists()
    summary='已隔离' if isolated else (identity.get('name') or '未确认客户')+' · '+identity.get('reason','旧任务未分配')
    from customer_identity import read
    comparison=read(path/'剪法对比.json')
    if comparison.get('note'):summary+=' · '+comparison['note']
    return self.send(dict(customer=summary,selectedSummary=comparison.get('summary',''),canIsolate=bool(identity.get('main') and not isolated),thread=events.get('thread.started',{}).get('thread_id'),done='turn.completed' in events,prompt=readfile('请求.txt'),reply=readfile('决策.txt'),applied=readfile('执行.json'),image=(path/'素材索引.jpg').exists()))
   name=pick() if self.path=='/pick' else data.get('dir','').strip().strip('"')
   parent=None
   if self.path=='/revise':
    pid=data.get('id','')
    parent=jobs.get(pid)
    if not parent or parent['pct']!=100 or not re.fullmatch('[0-9a-f]{18}',pid):raise ValueError('请先选择已完成的作品')
    if not str(data.get('brief','')).strip():raise ValueError('请输入修改要求')
    name=name or parent.get('folder','')
    if not name or not Path(name).is_dir():raise ValueError('请重新选择原素材文件夹')
   if not name:return self.send({})
   if not re.match(r'^[a-zA-Z]:[\\/]',name):raise ValueError('请使用本机完整路径')
   folder=Path(name).resolve(strict=True)
   if not folder.is_dir() or folder==Path(folder.anchor) or folder in (ROOT,*ROOT.parents) or folder.is_relative_to(tasks):raise ValueError('请选独立的素材子目录')
   fs=files(folder);main=mainclip(fs)
   if self.path in ['/pick','/inspect']:return self.send(dict(dir=str(folder),main=main.name,count=len(fs)))
   mode=data.get('mode','reference' if data.get('reference') else 'auto')
   if mode not in ('auto','none','direct','brand','reference'):raise ValueError('请选择封面方式')
   title=data['title'].strip()
   if not title and mode in ('direct','none'):title=(parent or {}).get('title') or folder.name[:12]
   number=str(data.get('taskNo',(parent or {}).get('taskNo',''))).strip()
   if number and not re.fullmatch(r'[\w-]{1,32}',number):raise ValueError('任务编号限 32 位，可用中文、字母、数字、短横线和下划线')
   if self.path not in ('/start','/revise') or not 1<=len(title)<=12 or re.search(r'[{}\\\r\n]',title):raise ValueError('请填写 1 至 12 字标题')
   ref=data.get('reference','') if mode in ('direct','brand','reference') else ''
   content=None
   if ref=='inherit' and parent:
    src=tasks/pid/'参考封面.jpg'
    if src.is_file():content=src.read_bytes()
   elif ref:
    import base64,io
    from PIL import Image,ImageOps
    try:
     raw=base64.b64decode(ref,validate=True)
     if len(raw)>8388608:raise ValueError()
     with Image.open(io.BytesIO(raw)) as im:
      if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>32000000:raise ValueError()
      im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((3840,3840))
      buf=io.BytesIO();im.save(buf,'JPEG',quality=95);content=buf.getvalue()
    except Exception:raise ValueError('请使用有效的 JPG、PNG 或 WebP 封面，最大 8 MB')
   if mode in ('direct','brand','reference') and not content:raise ValueError('请先上传封面图片')
   env=environment('check')
   if env['state']!='ready':raise ValueError(env['msg'])
   with lock:
    key=new_key()
    family=parent.get('family',pid) if parent else key
    version=1+max((x.get('version',1) for x in jobs.values() if x.get('family',x['id'])==family),default=0)
    profile='isolated-'+key
    j=dict(id=key,profile=profile,mode=mode,title=title,taskNo=number,pct=1,msg='准备素材',folder=str(folder),family=family,version=version,parent=pid if parent else '')
    j['inputs']=snapshot(folder,fs)
    j['requestedMode']=mode
    (tasks/key).mkdir()
    if content:
     (tasks/key/'参考封面.jpg').write_bytes(content)
     j['rememberCover']=mode=='reference' and data.get('remember') is True
    if parent and not parent.get('folder'):
     parent['folder']=str(folder);save(parent)
    (tasks/key/'要求.txt').write_text(str(data.get('brief',''))[:500],encoding='utf8');enqueue(j)
   self.send({'id':key})
  except ValueError as e:self.send({'error':str(e)},400)
  except Exception as exc:
   diagnostics.record('error','operation',exc)
   self.send({'error':'无法打开该目录，请检查路径或权限'},400)

def open_window():
 url='http://'+host
 for vendor in ('Microsoft/Edge/Application/msedge.exe','Google/Chrome/Application/chrome.exe'):
  for base in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
   if not os.environ.get(base):continue
   exe=Path(os.environ[base])/vendor
   if exe.is_file():
    sp.Popen([str(exe),'--app='+url,'--window-size=1200,900','--no-first-run','--no-default-browser-check'],creationflags=sp.CREATE_NO_WINDOW)
    return
 webbrowser.open(url)

if __name__=='__main__':
 try:srv=ThreadingHTTPServer(('127.0.0.1',port),H)
 except OSError:
  if '--desktop' in sys.argv:raise
  import urllib.request
  with urllib.request.urlopen('http://'+host+'/jobs',timeout=2) as r:assert isinstance(json.load(r),list)
  open_window();sys.exit()
 restore()
 if '--desktop' in sys.argv:
  name=os.environ['YINGZHI_STATUS']
  tmp=Path(name+'.tmp')
  tmp.write_text('100|正在打开工作台|'+os.environ['YINGZHI_RESULT'],encoding='utf8')
  os.replace(tmp,name)
 print('映织工作台 http://'+host+'   制作期间请保持窗口开启',flush=True)
 if '--test' not in sys.argv:open_window()
 Thread(target=idle,daemon=True).start()
 Thread(target=consume,name='剪辑队列',daemon=True).start()
 srv.serve_forever()
