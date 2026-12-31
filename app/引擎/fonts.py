from learn import *
from fontTools.ttLib import TTFont
import tempfile, threading, re
from functools import lru_cache

LIB=ROOT/'字体库'
ROLES={'标题':'咏宏体','正文':'粗体','注释':'细体','重点':'知新体','结尾':'江湖体'}
EXT={'.ttf','.otf','.ttc','.otc'}
mutex=threading.Lock()

def write_local(name,data):
 LIB.mkdir(exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=LIB,delete=False,suffix='.tmp',mode='w',encoding='utf8') as t:
  json.dump(data,t,ensure_ascii=False,indent=2)
 try:os.replace(t.name,LIB/name)
 finally:Path(t.name).unlink(missing_ok=True)

def settings():
 try:
  v=json.loads((LIB/'用途.json').read_text(encoding='utf8'))
  return v if isinstance(v,dict) else {}
 except (OSError,ValueError):return {}

@lru_cache(maxsize=4096)
def faces(path,size,stamp):
 if not 0<size<=128*1024*1024:raise ValueError('文件大小不支持')
 with path.open('rb') as stream:h=stream.read(12)
 if h[:4] not in (b'OTTO',b'true',b'ttcf',bytes.fromhex('00010000')):raise ValueError('字体格式不正确')
 count=int.from_bytes(h[8:12],'big') if h.startswith(b'ttcf') else 1
 if not 1<=count<=128:raise ValueError('字体集合无效')
 result=[]
 for idx in range(count):
  with TTFont(path,fontNumber=idx,lazy=True) as f:
   family=f['name'].getDebugName(1)
   if not family or re.search(r'[{}\\\x00-\x1f]',family) or len(family)>128:raise ValueError('字体名称不支持')
   if not f.getBestCmap() or not any(k in f for k in ('glyf','CFF ','CFF2')):raise ValueError('缺少字形')
   weight=max(1,min(1000,int(f['OS/2'].usWeightClass))) if 'OS/2' in f else 400
   label=f['name'].getDebugName(4) or family
   result.append(dict(id=path.name+'#'+str(idx),label=label,family=family,weight=weight,index=idx,file=path.name))
 return result

def inspect_file(path):
 stat=path.stat()
 return faces(path,stat.st_size,stat.st_mtime_ns)

def library():
 result=[]
 for path in sorted(LIB.glob('*')):
  if path.suffix.lower() not in EXT or path.is_symlink():continue
  try:result.extend(inspect_file(path))
  except Exception:continue
 return result

def cache_dirs():
 roots=[]
 if os.getenv('JIANYING_DATA_DIR'):roots.append(Path(os.environ['JIANYING_DATA_DIR']))
 bases=[Path(os.environ['LOCALAPPDATA'])]
 if os.name=='nt':
  import ctypes
  for drive in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
   d=Path(drive+':/')
   if ctypes.windll.kernel32.GetDriveTypeW(str(d))==3:bases.extend([d,d/'Program Files',d/'Program Files (x86)'])
 for base in bases:
  for name in ('JianyingPro','CapCut'):roots.append(base/name/'User Data')
 for root in dict.fromkeys(roots):
  for sub in ('Cache/effect','Cache/AITextTemplate/Resource','Resources/Font'):
   path=root/sub
   if path.is_dir():yield path

def cached(roots):
 for base in roots:
  for folder,dirs,files in os.walk(base):
   dirs[:]=[n for n in dirs if not (Path(folder)/n).is_symlink() and not os.path.isjunction(Path(folder)/n)]
   for name in files:
    if Path(name).suffix.lower() in EXT:yield Path(folder)/name

def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def ingest(paths):
 LIB.mkdir(exist_ok=True)
 known=set()
 for f in LIB.iterdir():
  if f.suffix.lower() in EXT and f.is_file() and not f.is_symlink():
   try:known.add(digest(f))
   except OSError:pass
 stats=dict(added=0,duplicates=0,failed=0,errors=[])
 for item in paths:
  p=Path(item);tmp=None
  try:
   if p.suffix.lower() not in EXT or p.is_symlink() or not p.is_file():raise ValueError()
   inspect_file(p)
   key=digest(p)
   if key in known:stats['duplicates']+=1;continue
   dest=LIB/p.name
   if dest.exists():dest=LIB/(p.stem[:100]+'-'+key[:12]+p.suffix)
   if dest.exists():raise FileExistsError()
   with tempfile.NamedTemporaryFile(dir=LIB,delete=False,suffix='.tmp') as out:
    tmp=Path(out.name)
    with p.open('rb') as src:shutil.copyfileobj(src,out)
   if digest(tmp)!=key:raise ValueError()
   tmp.rename(dest)
   known.add(key);stats['added']+=1
  except Exception:
   stats['failed']+=1
   if len(stats['errors'])<4:stats['errors'].append(p.name)
  finally:
   if tmp:tmp.unlink(missing_ok=True)
 return stats

def manage(action,values=None,picker=None,mode=None,preferred=None):
 if not mutex.acquire(False):raise ValueError('字体库正在处理，请稍后重试')
 try:
  status={}
  if action=='scan':
   roots=list(cache_dirs())
   status=dict(roots=len(roots),**ingest(cached(roots)))
  elif action=='local':
   paths=picker()
   status=ingest(paths) if paths else dict(cancelled=True)
  elif action not in ('list','save'):raise ValueError('未知字体操作')
  entries=library()
  ids={f['id'] for f in entries}
  if action=='save':
   if not isinstance(values,dict) or set(values)!=set(ROLES) or any(not isinstance(v,str) or (v and v not in ids) for v in values.values()):raise ValueError('字体已变动，请重新打开字体管理')
   if mode is None:mode='fixed' if any(values.values()) else 'free'
   if mode not in ('free','preferred','fixed'):raise ValueError('请选择字体模式')
   if preferred is None:preferred=[]
   if not isinstance(preferred,list) or any(not isinstance(v,str) or v not in ids for v in preferred):raise ValueError('请重新选择偏好字体')
   if mode=='preferred' and not preferred:raise ValueError('请至少勾选一款偏好字体')
   write_local('用途.json',dict(values,_mode=mode,_preferred=list(dict.fromkeys(preferred))))
  return dict(fonts=[dict(f,style=profile_face(f)) for f in entries],roles=list(ROLES),**config(),**status)
 finally:mutex.release()

class FontMap(dict):
 def __init__(self):
  super().__init__({k:None for k in ('咏宏体','粗体','细体','江湖体','知新体')})
  self.sources={}

def inventory():
 names=FontMap()
 options=[]
 for root in (Path('C:/Windows/Fonts'),Path(os.environ['LOCALAPPDATA'])/'Microsoft/Windows/Fonts',LIB):
  for p in sorted(root.glob('*')):
   if p.suffix.lower() not in ('.ttf','.otf','.ttc','.otc'):continue
   try:
    if root==LIB:inspect_file(p)
    with p.open('rb') as stream:
     header=stream.read(12)
    count=int.from_bytes(header[8:12],'big') if header.startswith(b'ttcf') else 1
    for idx in range(min(count,256)):
     with TTFont(p,fontNumber=idx,lazy=True) as f:
      vals={n.toUnicode().strip().replace('詠','咏') for n in f['name'].names if n.nameID in (1,4,6,16)}
      family=f['name'].getDebugName(1)
      if not family:continue
      weight=f['OS/2'].usWeightClass if 'OS/2' in f else 400
      labels=vals|{p.stem.strip()}
      if any('jianghuti' in v.lower().replace(' ','').replace('-','') for v in labels):labels.add('江湖体')
      for k in names:
       if k in ('粗体','细体'):
        hit=k in labels or (root==LIB and p.stem.startswith(k+'-'))
       else:hit=any(k in label for label in labels)
       if hit and (k not in names.sources or root==LIB and names.sources[k]['root']!='字体库' or (names.sources[k]['root']==str(root) and abs(weight-400)<abs(names.sources[k]['weight']-400))):
        names[k]=family
        names.sources[k]=dict(root=str(root),file=p.name,index=idx,weight=weight)
      if 'YaHei' in family or root!=Path('C:/Windows/Fonts'):options.append([p.name,family])
   except (OSError,ValueError,KeyError):continue
   except Exception as exc:print('字体读取失败',p.name,type(exc).__name__,file=sys.stderr)
 names['粗体']=names['粗体'] or 'Microsoft YaHei'
 names['细体']=names['细体'] or 'Microsoft YaHei Light'
 cfg=config()
 selected=cfg['selected'] if cfg['mode']=='fixed' else {}
 if any(selected.values()):
  table={x['id']:x for x in library()}
  for role,key in ROLES.items():
   face=table.get(selected.get(role,''))
   if face:
    names[key]=face['family']
    names.sources[key]=dict(face,root=str(LIB),manual=True)
 write_local('检测.json',dict(names=names,found=options,sources=names.sources,missing=[k for k in names if k not in names.sources]))
 return names



# Per-job typography. Only bounded, anonymous descriptions go to the planner.
def config():
 raw=settings()
 fixed={r:raw.get(r,'') for r in ROLES}
 mode=raw.get('_mode','fixed' if any(fixed.values()) else 'free')
 return dict(mode=mode,selected=fixed,preferred=raw.get('_preferred',[]))

def face_path(face):
 return (Path('C:/Windows/Fonts') if face.get('system') else LIB)/face['file']

@lru_cache(maxsize=256)
def coverage(path,idx,stamp):
 with TTFont(path,fontNumber=idx,lazy=True) as f:return frozenset(f.getBestCmap() or ())

def missing(face,text):
 p=face_path(face)
 try:codes=coverage(p,face['index'],p.stat().st_mtime_ns)
 except Exception:return set(text)
 return {c for c in text if not c.isspace() and ord(c) not in codes}

def profile_face(face):
 name=face['family']+' '+face['label']+' '+face['file']
 for pattern,style in [('江湖|jianghu|毛笔|行书|行楷','书法 · 情绪'),('咏宏|yonghong','标题 · 品牌'),('知新|zhixin','创意 · 强调'),('楷|kaiti','楷书 · 叙事'),('宋|serif|simsun|ming','宋体 · 典雅'),('黑体|yahei|sans','黑体 · 清晰')]:
  if re.search(pattern,name,re.I):return style
 return '醒目粗字' if face['weight']>=600 else '轻细字形' if face['weight']<400 else '常规字形'

@lru_cache(maxsize=256)
def preview_bytes(path,index,stamp,sample):
 from PIL import Image,ImageDraw,ImageFont
 from io import BytesIO
 font=ImageFont.truetype(str(path),32,index=index)
 img=Image.new('RGB',(340,58),'white')
 draw=ImageDraw.Draw(img);draw.text((8,29),sample,font=font,fill='#163d34',anchor='lm')
 out=BytesIO();img.save(out,'PNG');return out.getvalue()

def preview(fid):
 face=next((f for f in library() if f['id']==fid),None)
 if not face:raise ValueError('字体不存在')
 p=face_path(face)
 sample='走出自己的路 2027'
 if missing(face,'走出自己的路'):sample='Yingzhi 2027'
 return preview_bytes(p,face['index'],p.stat().st_mtime_ns,sample)

def pool():
 out=library()
 for name in ('msyh.ttc','msyhbd.ttc','msyhl.ttc','simkai.ttf','simsun.ttc'):
  try:
   f=inspect_file(Path('C:/Windows/Fonts')/name)[0]
   out.append(dict(f,system=True,id='win:'+f['id']))
  except Exception:continue
 return {f['id']:f for f in out}

def candidates(job,brief,title):
 from project_memory import related
 from customer_identity import read
 cfg=config();allfaces=pool()
 recent=[];styles=[]
 if not re.search('忽略历史|恢复默认|重新随机|不参考历史',brief):
  for other,_,_ in related(job):
   history=read(other/'风格.json')
   past=history.get('typefaces',{})
   if history and len(styles)<3:styles.append({k:history.get(k) for k in ('theme','color','effect','offset','fx','layout','music')})
   if past:recent.append({r:v['id'] for r,v in past.items() if isinstance(v,dict) and 'id' in v})
   if len(recent)>=3:break
 allowed=cfg['preferred'] if cfg['mode']=='preferred' else allfaces
 items=[k for k in allowed if k in allfaces]
 if not items and cfg['mode']=='preferred':raise ValueError('偏好字体已移走，请在字体管理中重新选择')
 def rank(k):
  f=allfaces[k]
  return (not any(n and n in brief for n in (f['family'],f['label'],Path(f['file']).stem)),sum(k in x.values() for x in recent),bool(f.get('system')))
 items.sort(key=rank)
 if len(items)>36:
  system=[k for k in items if allfaces[k].get('system')]
  items=list(dict.fromkeys(items[:36-len(system)]+system))
 cfg.update(options=items,recent=recent,styles=styles)
 descriptions=[[i,profile_face(allfaces[k]),allfaces[k]['weight'],not missing(allfaces[k],title),sum(k in x.values() for x in recent)] for i,k in enumerate(items)]
 prompt='\n按主题、行业、说话情绪和画面设计全片视觉。另给 visual 对象：body、accent、ending 为字体编号，正文清晰易读，标题与重点共用强调字体，结尾可沿用。全片优先2款，最多3款。相当时减少近期重复。color 从金色、白色、蓝色、红色选，effect 从渐显、弹入、向右露出、静态、放大选，position 从偏上、居中、偏下选，sound 从轻柔、清脆、动感、无选，why 简述取舍。遵守用户指定。字体项为[编号,风格参考,字重,覆盖标题,近期使用次数]。'
 if cfg['mode']=='fixed':prompt+='固定用途由本机执行。'
 prompt+=json.dumps(descriptions,ensure_ascii=False)
 prompt+='按内容比较两种视觉方案后只交付一套。新年祝福重人情与留白；工艺、数据讲解重层级、对比和细节；观点表达跟随重音。不要习惯性选第一个编号或总用金色渐显。'
 if styles:
  prompt+='近期主题、色值、动效、位置偏移和音效编号如下。用户未要求沿用时，避免整套重复，优先在字体、配色、动效中改变两项。'+json.dumps(styles,ensure_ascii=False)
 return cfg,prompt

def resolve_faces(cfg,visual,theme,previous,brief):
 allfaces=pool();items=[k for k in cfg['options'] if k in allfaces]
 mode=cfg['mode'];recent=cfg['recent']
 old=(previous or {}).get('typefaces',{})
 if old and not re.search('换字体|更换字体|换字形|换风格|重新搭配',brief) and all(f['id'] in allfaces and (mode!='preferred' or f['id'] in items) for f in old.values()) and mode!='fixed':
  return {r:allfaces[f['id']] for r,f in old.items()}
 result={}
 for group,roles in [('body',['正文','注释']),('accent',['标题','重点']),('ending',['结尾'])]:
  idx=visual.get(group)
  preferred=cfg['options'][idx] if type(idx)==int and 0<=idx<len(cfg['options']) else ''
  def score(k):
   face=allfaces[k];w=face['weight'];style=profile_face(face)
   s=12 if k==preferred else 0
   if group=='body':s+=4*('清晰' in style)-abs(450-w)/120-3*('书法' in style)
   else:
    s+=3*any(word in style for word in {'温暖':['典雅','叙事','书法'],'商务':['清晰','品牌','典雅'],'活力':['创意','醒目','情绪']}[theme])
    s+=min(3,w/300)
    if group=='accent' and k==result.get('正文',{}).get('id'):s-=6
    if group=='ending' and k==result.get('重点',{}).get('id'):s+=4
   return s-2*sum(x.get(roles[0])==k for x in recent)
  choice=max(items,key=score,default=None)
  for role in roles:
   key=cfg['selected'].get(role) if mode=='fixed' else None
   if key and key not in allfaces:raise ValueError(role+'指定字体已移走，请重新选择')
   if key or choice:result[role]=allfaces[key or choice]
 if mode!='fixed' and recent and len(items)>1 and all(recent[0].get(r)==v['id'] for r,v in result.items()) and not re.search('保持|沿用|指定|字体',brief):
  alternatives=[k for k in items if k not in {result['正文']['id'],result['重点']['id']}]
  if alternatives:
   key=min(alternatives,key=lambda k:(bool(missing(allfaces[k],"新的一年")),sum(k in x.values() for x in recent)))
   result['标题']=result['重点']=allfaces[key]
 return result

def apply_faces(names,look,rows,title,subtitle):
 current=pool()
 chosen=look.get('typefaces',{})
 changes=[]
 for role,key in ROLES.items():
  if role not in chosen:continue
  f=current.get(chosen[role]['id'])
  texts=[text for _,_,text in rows]
  if role=='标题':texts=[title]+[s for s in texts if re.fullmatch(r'(告别了|迎来了|在)?20\d\d',s)]
  if role=='结尾':texts=texts[-1:]
  if role=='注释':texts.append(subtitle)
  text=''.join(texts)
  bad=missing(f,text) if f else set(text)
  if bad:
   options=[current.get(a['id']) for a in chosen.values()]+[current.get('win:msyh.ttc#0')]
   alt=next((a for a in options if a and not missing(a,text)),None)
   changes.append(role+'：'+('缺字，改用'+alt['family'] if alt else '存在缺字，请检查')+'（'+''.join(sorted(bad)[:10])+'）')
   f=alt or f
  if f:names[key]=f['family'];names.sources[key]=f
 return changes
