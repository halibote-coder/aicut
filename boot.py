import os,sys,shutil,subprocess as sp,ctypes,webbrowser,socket,traceback,time,urllib.request,zipfile,json,re,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
url='https://github.com/halibote-coder/aicut/releases/latest/download/'
def get(name):
 with urllib.request.urlopen(url+name,timeout=6) as r:
  b=r.read(8000001)
  if len(b)>8000000:raise ValueError(name)
  return b
def ver(s):
 if not re.fullmatch(r'\d+\.\d+\.\d+',s):raise ValueError(s)
 return tuple(map(int,s.split('.')))
def apply(data,sig):
 with tempfile.TemporaryDirectory(dir=root) as tmp:
  p=Path(tmp)
  (p/'app.zip').write_bytes(data);(p/'app.sig').write_bytes(sig)
  sp.run([str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'),'-NoProfile','-NonInteractive','-Command',"""$ErrorActionPreference='Stop';$rsa=New-Object System.Security.Cryptography.RSACryptoServiceProvider;$rsa.FromXmlString([IO.File]::ReadAllText('../public.xml'));if(!$rsa.VerifyData([IO.File]::ReadAllBytes('app.zip'),'SHA256',[IO.File]::ReadAllBytes('app.sig'))){exit 1}"""],cwd=p,check=True,creationflags=sp.CREATE_NO_WINDOW)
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
   backup=Path('rollback')
   if backup.exists():raise ValueError('rollback pending')
   backup.mkdir()
   for f in files:
    (backup/f).parent.mkdir(exist_ok=True)
    if f.exists():shutil.copy2(f,backup/f)
   (backup/'ready').touch()
   for f,s in files.items():
    (p/'new').write_text(s,encoding='utf8');os.replace(p/'new',f)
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
  open_window();return
 os.environ.update(PYTHONUTF8='1',FFMPEG=str(root/'runtime/ffmpeg.exe'),PYTHONNOUSERSITE='1')
 os.environ.pop('PYTHONPATH',None)
 app=Path(os.environ['LOCALAPPDATA'])/'OpenAI/Codex/bin'
 exe=shutil.which('codex.exe') or next(iter(sorted(app.glob('*/codex.exe'),key=lambda p:p.stat().st_mtime,reverse=True)),None)
 if exe:os.environ['AICUT_CODEX']=str(exe)
 recover()
 if '--check' in sys.argv:check();return
 try:
  if ver(get('version').decode().strip())>ver(Path('version').read_text().strip()):
   apply(get('app.zip'),get('app.sig'))
 except Exception:
  Path('update.log').write_text(traceback.format_exc(),encoding='utf8');recover()
 with open('server.log','a',encoding='utf8') as log:
  sp.run([sys.executable,'工作台/server.py'],stdout=log,stderr=log,creationflags=sp.CREATE_NO_WINDOW,check=True)
if __name__=='__main__':
 try:main()
 except Exception:
  Path('error.log').write_text(traceback.format_exc(),encoding='utf8')
  if '--check' in sys.argv:raise
  ctypes.windll.user32.MessageBoxW(0,'请查看 '+str(root/'error.log'),'映织启动失败',16)