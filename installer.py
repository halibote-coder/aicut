from pathlib import Path as P
import zipfile,subprocess as sp,sys,hashlib,tempfile,os
base=P(sys.argv[1])
assert hashlib.sha256(base.read_bytes()).hexdigest()=='f5604e9a58524229f5a07c8d88979619ad21ce4ff768fe3e14104f229714842f'
pem=P(sys.base_prefix)/'Lib/codex-rejected-cas.pem'
if hashlib.sha256(pem.read_bytes()).hexdigest()!='c916ce1b14ed8ca69e9b5c9fab22799a900dd610d6d4ec9b1347f4fd48e53718':
 raise RuntimeError('Unexpected runtime certificate resource')
v=P('version').read_text().strip()
exe=P('Yingzhi-Setup-'+v+'-x64.exe').resolve()
compiler=[r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe','/nologo','/target:winexe','/win32icon:Yingzhi.ico','/platform:x64','/codepage:65001','/r:Microsoft.CSharp.dll','/r:System.Drawing.dll']
with tempfile.TemporaryDirectory(dir='.') as td:
 d=P(td).resolve()
 with zipfile.ZipFile(base) as orig,zipfile.ZipFile('app.zip') as app,zipfile.ZipFile(d/'bundle.zip','w',8,compresslevel=5) as z:
  assert app.read('version').decode()==v
  if hashlib.sha256(orig.read('runtime/Lib/ssl.py')).hexdigest()!='95480a05e5fa7c3bb21ad342e4657381c0eb3812e6b8a328a5ab3cca8d16f993':
   raise RuntimeError('Unexpected runtime SSL module')
  z.write(pem,'runtime/Lib/codex-rejected-cas.pem')
  for dll in ('Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll'):
   (d/dll).write_bytes(orig.read(dll))
  sp.run(compiler+['/r:'+str(f) for f in d.glob('*.dll')]+['/out:'+str(d/'Yingzhi.exe'),'Desktop.cs'],check=True)
  for n in orig.namelist():
   if n in app.namelist() or n in ['boot.py','Yingzhi.exe','工作台/EDITING.md']:continue
   z.writestr(n,orig.read(n))
  z.write(d/'Yingzhi.exe','Yingzhi.exe')
  z.write('boot.py','boot.py');z.write('EDITING.md','工作台/EDITING.md')
  for n in app.namelist():
   z.writestr(n,app.read(n).decode().replace('__BRAND__','通用').replace('__VERSION__',v).encode())
 sp.run(compiler+['/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll','/resource:'+str(d/'bundle.zip')+',bundle','/out:'+str(exe),'Setup.cs'],check=True)
 def test(path,expect):
  status=sp.run([exe,'/checkpath',path]).returncode
  print(path,status,flush=True)
  assert status==expect
 test(r'D:\Program Files (x86)\yingzhi\YingzhiStudio',5)
 test(r'C:\Windows\YingzhiStudio',5)
 test(d,2)
 test(d/'客户 目录'/'YingzhiStudio',0)
 assert not list((d/'客户 目录').iterdir())
 dest=d/'客户 目录'/'YingzhiStudio'
 result=sp.run([exe,'/extract',dest],capture_output=True)
 if result.returncode:raise RuntimeError(result.stderr.decode('mbcs','replace'))
 assert (dest/'version').read_text()==v
 sp.run([dest/'Yingzhi.exe','/verify',P.cwd()],check=True)
 sp.run([dest/'runtime/python.exe','-E','-s','-X','utf8','boot.py','--check'],cwd=dest,check=True)
 cert=dest/'runtime/Lib/codex-rejected-cas.pem'
 assert cert.read_bytes()==pem.read_bytes()
 cert.rename(cert.with_suffix('.saved'))
 sp.run([exe,'/repair',dest],check=True)
 assert cert.read_bytes()==pem.read_bytes()
 assert sp.run([exe,'/repair',dest]).returncode==2
 sp.run([dest/'runtime/python.exe','-E','-s','-X','utf8','boot.py','--check'],cwd=dest,check=True)
 print('PASS',exe.stat().st_size,flush=True)
