"""Bounded local outbox. Never serialize exceptions, request bodies or file paths."""
import os,json,time,secrets,threading,platform,subprocess,hashlib,sys,traceback
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
root=Path(os.environ['LOCALAPPDATA'])/'YingzhiDiagnostics'
version='__VERSION__'
lock=threading.RLock()
wake=threading.Event()
owner=token=''
active=False
recent=pending=None
gpu='unknown'
def enabled():return not (root/'disabled').exists()
def configure(on):
    with lock:
        root.mkdir(exist_ok=True)
        if on:(root/'disabled').unlink(missing_ok=True)
        else:
            (root/'disabled').touch()
            for f in root.glob('*.json'):f.unlink(missing_ok=True)
        wake.set()
def login(email='',ticket=''):
    global owner,token,active,recent,pending
    with lock:
        recent=pending=None
        owner=hashlib.sha256(email.strip().lower().encode()).hexdigest() if email else ''
        token=ticket or ''
        if token and not active:
            threading.Thread(target=worker,daemon=True).start()
            active=True
        wake.set()
def stage(n):
    return next(s for k,s in [(90,'draft'),(85,'review'),(62,'render'),(55,'audio'),(48,'cut'),(32,'plan'),(21,'match'),(12,'speech'),(0,'input')] if n>=k)
def record(kind,op,exc=None,user=None):
    global recent,pending
    try:
        with lock:
            if not owner or user not in (None,owner):return
            frames=[]
            if exc:
                for f in traceback.extract_tb(exc.__traceback__)[-8:]:
                    mod=Path(f.filename).stem
                    if mod in 'server make director studio draft customer_memory customer_identity fonts voice_mix variation craft subprocess shutil pathlib json brand'.split():
                        frames.append(f'{mod}:{f.name}:{f.lineno}')
            reason=type(exc).__name__ if exc else ('UIError' if kind=='ui' else 'OK')
            for cls,label in [(FileNotFoundError,'MissingFile'),(PermissionError,'AccessDenied'),(TimeoutError,'Timeout'),(subprocess.TimeoutExpired,'Timeout'),(subprocess.CalledProcessError,'ProcessFailed'),(MemoryError,'Memory')]:
                if isinstance(exc,cls):reason=label;break
            if getattr(exc,'errno',None)==28:reason='DiskFull'
            if exc and 'ffmpeg' in str(getattr(exc,'cmd','')).lower():reason='FFmpegFailed'
            code=getattr(exc,'returncode',None) or getattr(exc,'winerror',None) or getattr(exc,'errno',0)
            eid=secrets.token_hex(16)
            data=dict(id=eid,ts=int(time.time()),v=version,kind=kind,op=op,reason=reason,code=int(code or 0),trace='|'.join(frames)[:480],os=platform.version(),gpu=gpu)
            if kind!='ok':
                recent=data
                pending=None
            if not enabled():return
            root.mkdir(exist_ok=True)
            dest=root/(owner+'-'+eid+'.json')
            temp=dest.with_suffix('.tmp')
            temp.write_text(json.dumps(data),encoding='ascii');temp.replace(dest)
            for f in sorted(root.glob('*.json'),key=lambda a:a.stat().st_mtime)[:-500]:f.unlink(missing_ok=True)
            wake.set()
    except Exception:pass
def flush():
    with lock:
        if not token or not enabled():return
        ticket=token
        files=list(root.glob(owner+'-*.json'))[:25]
    if not files:return
    items=[]
    for f in files:
        try:items.append(json.loads(f.read_text('ascii')))
        except (UnicodeError,ValueError):f.unlink(missing_ok=True)
    req=Request('https://www.gdznai.com/yingzhi-report.php',json.dumps(items).encode(),{'Content-Type':'application/json','X-YZ-Ticket':ticket})
    with lock:
        if not enabled() or token!=ticket:return
    with urlopen(req,timeout=8) as r:
        if r.url!=req.full_url:return
        ok=json.loads(r.read(2048))
    for f in files:
        if f.stem.split('-')[-1] in ok:f.unlink(missing_ok=True)
    if len(files)==25:wake.set()
def worker():
    global gpu
    while True:
        wake.wait(60);wake.clear()
        try:
            if not enabled() or not token:continue
            if gpu=='unknown':
                gpu='other'
                try:
                    import winreg
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DEVICEMAP\VIDEO') as k:
                        path=winreg.EnumValue(k,0)[1]
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path[len('\\Registry\\Machine\\'):]) as k:
                        name=winreg.QueryValueEx(k,'DriverDesc')[0].upper()
                        gpu=next((v for v in ('NVIDIA','INTEL','AMD','RADEON') if v in name),'other')
                except Exception:pass
            flush()
        except Exception:time.sleep(15)

def feedback(op):
    global pending
    with lock:
        if not token or op not in ('operation','input','speech','plan','cut','audio','render','draft','page'):
            return False
        ticket=token
        if not pending or pending['op']!=op:
            detail=''
            if recent and time.time()-recent['ts']<1800:
                detail=(recent['op']+':'+recent['reason']+'|'+recent['trace'])[:480]
            pending=dict(id=secrets.token_hex(16),ts=int(time.time()),v=version,kind='error',op=op,
                         reason='UserFeedback',code=recent['code'] if detail else 0,trace=detail,
                         os=platform.version(),gpu=gpu)
        item=pending
    try:
        req=Request('https://www.gdznai.com/yingzhi-report.php',json.dumps([item]).encode(),{'Content-Type':'application/json','X-YZ-Ticket':ticket})
        with urlopen(req,timeout=8) as r:
            if r.url!=req.full_url or item['id'] not in json.loads(r.read(2048)):return False
        with lock:
            if pending is item:pending=None
        return True
    except Exception:return False
