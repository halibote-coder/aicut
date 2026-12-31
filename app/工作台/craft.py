"""Per-job decisions, explicit vocabulary and local cut comparison."""
import json,re
from difflib import SequenceMatcher
from customer_identity import read,write
from project_memory import related

GUIDE="""
视觉导演：visual.layout 从「左栏」「右栏」「错层」「居中」择一，按主体留白和语气安排，避免重复上次构图。camera 仅用于有含义的完整人物段，强调观点时轻推，承诺或段落收束时缓退，保持长短节奏，不遮盖插镜。导演 facts 每项使用原话的连续短语，跨句可拼接，另在 director.evidence 提供同义概括的原话证据，例如 {"12":[[12,13],"原话连续片段"]}，键为 facts 所标的原句编号。不得改变否定、数量、承诺、条件和术语。术语表只用于原话校字。
"""
def clean(s):return re.sub(r'[^\w]','',s).lower()
def canonical(s,soft=True):
 s=re.sub(r'[^\w%.％]','',s).lower().replace('％','%')
 s=re.sub('[零一二三四五六七八九]{4}',lambda m: m[0].translate(str.maketrans('零一二三四五六七八九','0123456789')),s)
 for a,b in [('并未','未'),('没有','没'),('确保','保证'),('保障','保证'),('持续','继续'),('提升','提高'),('交货','交付'),('答疑','解答'),('研制','开发')]:
  s=s.replace(a,b)
 if not soft:return s
 s=re.sub('会(?=更加)|去(?=开拓)','',s)
 return re.sub('[的了呀啊呢呃嗯]','',re.sub('地?去(?=学习|开发|解答|走访)|地(?=学习|解答)','',s))

def protected(s):
 return re.findall(r'\d+(?:\.\d+)?%?|[零一二三四五六七八九十百千万亿]+|不|未|没|无|仅|只|除非|至少|至多|必须|可能|如果|禁止|不能|不会|尚|约|才|限|前提|溢价|议价',s)

def entails(key,text):
 # Compare only the span that carries the fact; don't ignore a preceding negation.
 return any(span_match(canonical(key,v),canonical(text,v)) for v in (False,True))
def span_match(k,s):
 if not k:return False
 at=s.find(k)
 while at>=0:
  if not re.search(r'(不|没|未|无|不能|不会|尚未|禁止|可能|仅|只|至少|至多|约|必须|如果|未能|并非|不得|无需|不再|不保证|无法|从未|并不|没有|尚不|不一定|不可)$',s[:at]) and not (at and s[at-1].isdigit() and k[0].isdigit()) and not (s[at+len(k):][:1].isdigit() and k[-1].isdigit()):
   if not (k[-1].isdigit() and s[at+len(k):][:1] in ('%','.','万','亿','千','百','十')) and not (k[0].isdigit() and at and s[at-1]=='.'):return True
  at=s.find(k,at+1)
 return False

def windows(rows,anchor=None):
 for pos,(idx,text) in enumerate(rows):
  if anchor is not None and idx!=anchor:continue
  for lo in range(max(0,pos-4),pos+1):
   for hi in range(pos+1,min(len(rows),lo+5)+1):
    part=rows[lo:hi]
    if any(b[0]!=a[0]+1 for a,b in zip(part,part[1:])):continue
    yield ''.join(x[1] for x in part)

def evidence(meta,i,key,rows):
 refs=meta.get('evidence',{})
 item=refs.get(str(i)) if isinstance(refs,dict) else None
 if not isinstance(item,list) or len(item)!=2:return
 ids,phrase=item
 if not isinstance(ids,list) or not 1<=len(ids)<=5 or not all(type(x)==int for x in ids) or i not in ids or ids!=list(range(ids[0],ids[0]+len(ids))):return
 if not isinstance(phrase,str) or len(clean(phrase))<3 or protected(key)!=protected(phrase):return
 by_id=dict(rows)
 if not all(j in by_id for j in ids) or not entails(phrase,''.join(by_id[j] for j in ids)):return
 if SequenceMatcher(None,canonical(key),canonical(phrase)).ratio()>=.6:return phrase

def terms(job,brief):
 known={}
 if not re.search('忽略历史|不参考历史|恢复默认',brief):
  for p,_,_ in related(job):
   for k,v in read(p/'客户术语.json').items():
    if re.fullmatch(r'[\w·-]{2,24}',k) and isinstance(v,str) and re.fullmatch(r'[\w·-]{2,24}',v):known.setdefault(k,v)
 local={};saved={}
 for clause in re.split('[，。；;、,\n]',brief):
  m=re.search(r'(?:术语|纠正|字幕|把|将|记住)[：: ]*[“「"]?([\w·-]{2,24}?)[”」"]?\s*(?:改成|改为|写作|写成|→|->|=>|统一为)\s*[“「"]?([\w·-]{2,24})[”」"]?\s*$',clause)
  if not m or re.search('不要改|不改|不要把|不要将',clause):continue
  a,b=m.groups()
  if a==b or re.findall(r'\d+',a)!=re.findall(r'\d+',b):continue
  local[a]=b
  if not re.search('本次|这次|本条|这条|不记住|不要记住|仅本片',brief):saved[a]=b
 if known or saved:write(job/'客户术语.json',dict(list({**saved,**{k:v for k,v in known.items() if k not in saved}}.items())[:60]))
 known.update(local)
 return dict(list(local.items())+[(k,v) for k,v in known.items() if k not in local][:60])

def correct(d,mapping):
 if not mapping:return d
 rx=re.compile('|'.join(map(re.escape,sorted(mapping,key=len,reverse=True))))
 def sub(s):return rx.sub(lambda m:mapping[m[0]],s) if isinstance(s,str) else s
 out=dict(d,cuts=[[i,sub(s),b] for i,s,b in d['cuts']],focus=[sub(x) for x in d.get('focus',[])],sub=sub(d.get('sub','')))
 meta=d.get('director')
 if isinstance(meta,dict):
  new=dict(meta)
  if isinstance(meta.get('facts'),list):new['facts']=[[v[0],sub(v[1])] if isinstance(v,list) and len(v)==2 else v for v in meta['facts']]
  if isinstance(meta.get('matches'),dict):new['matches']={k:[v[0],v[1],sub(v[2]),v[3]] if isinstance(v,list) and len(v)==4 else v for k,v in meta['matches'].items()}
  if isinstance(meta.get('evidence'),dict):new['evidence']={k:[v[0],sub(v[1])] if isinstance(v,list) and len(v)==2 else v for k,v in meta['evidence'].items()}
  out['director']=new
 return out

def camera(cuts,ids,beats,requested):
 if not isinstance(beats,dict):beats={}
 wishes={}
 if isinstance(requested,list):
  for v in requested:
   if isinstance(v,list) and len(v)==3 and type(v[0])==int and v[1] in ('in','out','pulse'):wishes[v[0]]=v[1]
 t=0;ranked=[]
 for k,(a,z,s,b) in enumerate(cuts):
  length=z-a;start=t;t+=length
  if b or length<1.75 or k==0:continue
  beat=beats.get(str(ids[k]))
  closing=beat in ('收束','情绪') or k==len(cuts)-1 or re.search('同行|感谢|期待|祝福',s)
  strong=beat in ('承诺','转折') or re.search('关键|核心|品质|价值|坚持|但是|专业|创新|风险|保证|交付|我们会',s)
  if not (closing or strong or ids[k] in wishes):continue
  mode=wishes.get(ids[k],'out' if closing else 'in')
  if mode=='pulse' and length<3:mode='in'
  zoom=round(min(1.12,1+.026*length),3)
  ranked.append((int(ids[k] in wishes)*3+int(bool(strong or closing)),length,k,start,t,mode,zoom))
 result={};used=[]
 for _,_,k,a,b,mode,zoom in sorted(ranked,reverse=True):
  if any(a<z+6 and b>x-6 for x,z in used):continue
  result[str(k)]=dict(source=ids[k],mode=mode,zoom=zoom)
  used.append((a,b))
  if len(result)>=max(1,int(t/14)):break
 return result

def join_short(cues):
 # Frame boundaries stay unchanged outside the groups being joined.
 cues=list(cues);i=0
 while i<len(cues):
  a,b,s=cues[i]
  if len(clean(s))>1 or len(cues)==1:i+=1;continue
  choices=[]
  for j in (i-1,i+1):
   if not 0<=j<len(cues):continue
   x,z,t=cues[j]
   if max(a,x)-min(b,z)>12:continue
   left=s in '的了上中着过吗呢吧啊下里'
   choices.append((int(max(b,z)-min(a,x)>165 or len(s+t)>16),0 if (j<i)==left else 1,len(t),j))
  if not choices:i+=1;continue
  j=min(choices)[-1];lo=min(i,j);x,y=cues[lo:lo+2]
  cues[lo:lo+2]=[(x[0],y[1],x[2]+y[2])];i=max(0,lo-1)
 return cues

def similarity(job):
 current=read(job/'执行.json');style=read(job/'风格.json')
 def seq(x):return [(a,b) for a,b,*_ in x['cuts']]
 def shots(x):return [(i,c[3],tuple(x.get('windows',{}).get(str(i),[]))) for i,c in enumerate(x['cuts']) if c[3]]
 def moves(x):return [(k,v.get('mode')) for k,v in sorted(x.get('camera',{}).items())]
 def ratio(a,b):return round(100*SequenceMatcher(None,a,b,autojunk=False).ratio())
 def look(s):
  return [str((r,s.get('typefaces',{}).get(r,{}).get('id'))) for r in ('正文','标题','结尾')]+[str((k,s.get(k,'居中' if k=='layout' else None))) for k in ('layout','effect','color','offset')]
 results=[]
 for p,_,same in related(job)[:5]:
  past=read(p/'执行.json');other=read(p/'风格.json')
  if not past.get('cuts') or not other:continue
  parts={'视觉':(ratio(look(style),look(other)),25),'声音':(50*sum(style.get(k)==other.get(k) for k in ('music','fx')),15),'运镜':(ratio(moves(current),moves(past)),10)}
  if same:
   parts.update({'选段顺序':(ratio(seq(current),seq(past)),30),'插镜':(ratio(shots(current),shots(past)),10),'开场':(100*int(seq(current)[:3]==seq(past)[:3]),10)})
  score=round(sum(v*w for v,w in parts.values())/sum(w for v,w in parts.values()))
  results.append(dict(job=p.name,same=bool(same),score=score,parts={k:v for k,(v,_) in parts.items()}))
 results.sort(key=lambda x:-x['score'])
 write(job/'相似度.json',dict(comparisons=results))
 if not results:return '暂无可比历史作品'
 best=results[0]
 return ('同主片综合' if best['same'] else '同客户风格')+f"相似度 {best['score']}%（按剪辑参数估算，参考 {best['job']}）"+'、'.join(f'{k} {v}%' for k,v in best['parts'].items())
