from pathlib import Path
import os,sys,json,sqlite3,hashlib,subprocess as sp,shutil,statistics,time
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0,str(ROOT/'依赖'))
ff=os.getenv('FFMPEG') or shutil.which('ffmpeg') or str(ROOT/'runtime/ffmpeg.exe')
def dump(p,obj):
 Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
def db():
 d=sqlite3.connect('学习中心/案例.sqlite')
 d.executescript('''CREATE TABLE IF NOT EXISTS refs(client TEXT,hash TEXT,name TEXT,report TEXT,PRIMARY KEY(client,hash));
 CREATE TABLE IF NOT EXISTS revisions(id INTEGER PRIMARY KEY,client TEXT,parent INTEGER,note TEXT,params TEXT);''')
 return d
def analyze(p):
 raw=sp.check_output([ff,'-v','error','-threads','2','-i',str(p),'-vf','fps=4,scale=90:160','-pix_fmt','rgb24','-f','rawvideo','-'],creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
 x=np.frombuffer(raw,np.uint8).reshape(-1,160,90,3).astype('f')
 if len(x)<2:raise ValueError(p)
 y=x@np.array([.213,.715,.072],dtype='f')
 delta=np.mean(abs(np.diff(x,axis=0)),axis=(1,2,3))
 cuts=[]
 for i in range(len(delta)):
  local=delta[max(0,i-5):i+6]
  if delta[i]<max(16,min(39,np.median(local)*2.1)) or delta[i]<max(delta[max(0,i-2):i+3]):continue
  t=(i+1)/4
  if not cuts or t-cuts[-1]>=.75:cuts.append(t)
 r,g,b=x.transpose(3,0,1,2)
 bright=(r>175)&(g>145)&(b<g-40)&(r>b+55)
 mask=bright[:,35:133].sum(axis=2)
 pos=np.where(mask.max(axis=1)>3)[0]
 heights=[(mask[i].argmax()+35)/160 for i in pos]
 gaps=np.diff([0]+cuts+[len(x)/4])
 return dict(seconds=len(x)/4,cuts=cuts,shot=round(float(np.median(gaps)),2),luma=round(float(y.mean()),2),contrast=round(float(y.std()),2),gold_y=round(statistics.median(heights),3) if heights else None,gold_frames=len(pos))
def learn(client,folder):
 d=db();reports={}
 for p in sorted(Path(folder).glob('*.mp4')):
  h='v2:'+hashlib.sha256(p.read_bytes()).hexdigest()
  row=d.execute('SELECT report FROM refs WHERE client=? AND hash=?',(client,h)).fetchone()
  info=json.loads(row[0]) if row else analyze(p)
  d.execute('INSERT OR REPLACE INTO refs VALUES(?,?,?,?)',(client,h,p.name,json.dumps(info)))
  d.commit(); reports[p.name]=info;print(p.name,info['shot'],flush=True)
 if not reports:raise ValueError('没有参考视频')
 avg={k:statistics.median([r[k] for r in reports.values() if r[k] is not None] or [.62]) for k in ('shot','luma','contrast','gold_y')}
 out=Path('客户')/client;out.mkdir(parents=True,exist_ok=True)
 dump(out/'参考片分析.json',dict(median=avg,clips=reports))
 from report import report
 report(out,folder,reports,avg)
 return avg
if __name__=='__main__':print(learn(*sys.argv[1:]))


