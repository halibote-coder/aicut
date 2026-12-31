import zipfile,os,re
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
v=Path('version').read_text().strip()
assert re.fullmatch(r'\d+\.\d+\.\d+',v)
with zipfile.ZipFile('app.zip','w',zipfile.ZIP_STORED) as z:
 def put(name,data):
  info=zipfile.ZipInfo(name)
  info.create_system=0
  z.writestr(info,data.encode('utf8'))
 put('version',v)
 names=['工作台/'+p for p in ('index.html','login.html','account.py','diagnostics.py','make.py','server.py','customer_identity.py','customer_memory.py','project_memory.py','director.py','craft.py')]+['引擎/'+p+'.py' for p in 'studio learn fonts voice_mix brand draft portable variation'.split()]
 for name in names:
  data=(Path('app')/name).read_text(encoding='utf8')
  if name=='引擎/variation.py':
   import base64
   assets={f:base64.b64encode((Path('pack')/f).read_bytes()).decode() for f in ['layout.json']+['fx%d.wav'%i for i in range(4)]+['music%d.mp3'%i for i in range(4)]+sorted(x.name for x in Path('pack').glob('sound*.mp3'))}
   data=data.replace('PACK=None','PACK='+repr(assets))
  if name=='工作台/make.py':
   text=Path('EDITING.md').read_text(encoding='utf8')
   assert data.count('PACKAGED_GUIDE=None')==1
   data=data.replace('PACKAGED_GUIDE=None','PACKAGED_GUIDE='+repr(text))
  if name.endswith('.py'):compile(data,name,'exec')
  put(name,data)