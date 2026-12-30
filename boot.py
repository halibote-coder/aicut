import os,sys,shutil,subprocess as sp,ctypes,webbrowser,socket,traceback,time,urllib.request,zipfile,json,re,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
url='https://github.com/halibote-coder/aicut/releases/latest/download/'
desktop='--desktop' in sys.argv
status=os.getenv('YINGZHI_STATUS','') if desktop else ''
def progress(n,label):
 if not status:return
 tmp=Path(status+'.tmp')
 tmp.write_text(str(n)+'|'+label,encoding='utf8')
 os.replace(tmp,status)
def get(name):
 with urllib.request.urlopen(url+name,timeout=8) as r:
  size=int(r.headers.get('Content-Length','0'))
  b=bytearray()
  while True:
   chunk=r.read(16384)
   if not chunk:break
   b.extend(chunk)
   if len(b)>8000000:raise ValueError(name)
   if name=='app.zip':
    progress(20+int(35*min(1,len(b)/size)) if size else 30,'正在下载更新  '+str(len(b)//1024)+' KB'+(' / '+str((size+1023)//1024)+' KB' if size else ''))
  return bytes(b)
def ver(s):
 if not re.fullmatch(r'\d+\.\d+\.\d+',s):raise ValueError(s)
 return tuple(map(int,s.split('.')))
def apply(data,sig):
 progress(56,'正在检查更新目录权限')
 try:
  for folder in [root,root/'工作台',root/'引擎']:
   with tempfile.NamedTemporaryFile(dir=folder) as probe:
    probe.write(b'check');probe.flush()
  for name in ('version','工作台/server.py','引擎/studio.py'):
   with open(root/name,'r+b'):pass
 except PermissionError:
  ctypes.windll.user32.MessageBoxW(0,'当前目录无法写入更新，请在默认用户目录重新安装。原作品请保留。','映织更新提示',48)
  raise
 progress(61,'正在验证更新签名')
 with tempfile.TemporaryDirectory(dir=root) as tmp:
  p=Path(tmp)
  (p/'app.zip').write_bytes(data);(p/'app.sig').write_bytes(sig)
  sp.run([str(root/'Yingzhi.exe'),'/verify',str(p.resolve())],check=True,timeout=20)
  with zipfile.ZipFile(p/'app.zip') as z:
   v=z.read('version').decode().strip()
   if ver(v)<=ver(Path('version').read_text().strip()):return
   files={}
   for n in z.namelist():
    if n=='version':continue
    if not re.fullmatch(r'(工作台|引擎)/[\w]+\.(py|html)',n):raise ValueError(n)
    s=z.read(n).decode().replace('__BRAND__',Path('brand').read_text().strip()).replace('__VERSION__',v)
    if n.endswith('.py'):compile(s,n,'exec')
    files[Path(n)]=s
   if not {Path('工作台/server.py'),Path('工作台/index.html'),Path('引擎/studio.py')}<=files.keys():raise ValueError('incomplete')
   files[Path('version')]=v
   progress(72,'正在安装 v'+v)
   backup=Path('rollback')
   if backup.exists():raise ValueError('rollback pending')
   backup.mkdir()
   for f in files:
    (backup/f).parent.mkdir(exist_ok=True)
    if f.exists():shutil.copy2(f,backup/f)
   (backup/'ready').touch()
   for f,s in files.items():
    (p/'new').write_text(s,encoding='utf8');os.replace(p/'new',f)
   progress(81,'正在检查新版本运行环境')
   check()
   (backup/'ready').unlink()
   shutil.rmtree(backup)
def recover():
 b=Path('rollback')
 if (b/'ready').exists():
  for f in b.rglob('*'):
   if f.is_file() and f.name!='ready':shutil.copy2(f,f.relative_to(b))
 if b.exists():shutil.rmtree(b)
def check():
 import ssl
 ssl.create_default_context()
 sp.run([sys.executable,'-c',"import sys;sys.path.insert(0,'工作台');import server,draft,brand,sherpa_onnx,tkinter;from PIL import Image"],check=True,timeout=60,creationflags=sp.CREATE_NO_WINDOW)
host='127.0.0.1:18768'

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

def main():
 mutex=ctypes.windll.kernel32.CreateMutexW(None,False,'Local\\YingzhiAicut18768')
 if ctypes.windll.kernel32.GetLastError()==183 and '--check' not in sys.argv:
  if desktop:
   with urllib.request.urlopen('http://'+host+'/jobs',timeout=4) as r:
    if not isinstance(json.load(r),list):raise RuntimeError('服务未启动')
   Path('desktop-session').write_text(status,encoding='utf8')
   progress(100,'恢复工作台|已连接正在运行的工作台')
  else:open_window()
  return
 os.environ.update(PYTHONUTF8='1',FFMPEG=str(root/'runtime/ffmpeg.exe'),PYTHONNOUSERSITE='1')
 os.environ.pop('PYTHONPATH',None)
 app=Path(os.environ['LOCALAPPDATA'])/'OpenAI/Codex/bin'
 exe=shutil.which('codex.exe') or next(iter(sorted(app.glob('*/codex.exe'),key=lambda p:p.stat().st_mtime,reverse=True)),None)
 if exe:os.environ['AICUT_CODEX']=str(exe)
 recover()
 if '--check' in sys.argv:check();return
 progress(8,'正在检查 GitHub 最新版本')
 result='已是最新版本'
 try:
  version=get('version').decode().strip()
  if ver(version)>ver(Path('version').read_text().strip()):
   progress(20,'发现新版本 v'+version)
   apply(get('app.zip'),get('app.sig'))
   if ver(Path('version').read_text().strip())<ver(version):raise ValueError('更新版本不一致')
   result='更新完成'
  else:
   progress(76,'当前版本已是最新')
 except Exception:
  Path('update.log').write_text(traceback.format_exc(),encoding='utf8');recover()
  result='更新未完成，使用本地版本'
  progress(83,result)
  if desktop:time.sleep(1)
 progress(90,'正在加载剪辑引擎')
 if desktop:
  Path('desktop-session').write_text(status,encoding='utf8')
  os.environ['YINGZHI_RESULT']=result
 with open('server.log','a',encoding='utf8') as log:
  sp.run([sys.executable,'工作台/server.py']+(['--desktop','--test'] if desktop else []),stdout=log,stderr=log,creationflags=sp.CREATE_NO_WINDOW,check=True)
if __name__=='__main__':
 try:main()
 except Exception:
  Path('error.log').write_text(traceback.format_exc(),encoding='utf8')
  if '--check' in sys.argv or desktop:raise
  ctypes.windll.user32.MessageBoxW(0,'请查看 '+str(root/'error.log'),'映织启动失败',16)