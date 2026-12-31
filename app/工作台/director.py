import json,re,craft


GUIDE="""
导演复核。先列独有事实、条件和结论，再比较同义录次的完整性、口误和上下句衔接。按语义段落设计节奏，转折、承诺、收束留人物。只在证据充分时插镜。按实际时间码求和控制总长，优先去重复和可独立删除的过渡。另在JSON顶层返回 director 对象：
{"takes":[[最佳原句编号,等义备选原句编号]],"facts":[[原句编号,"原话中的独有信息短语"]],"optional":[可安全删除的整句编号按删除优先次序],"beats":{"2":"转折"},"matches":{"3":[素材编号,索引起秒,"字幕原词","画面可见的对应细节"]}}
编号均为原句整数索引。facts 覆盖所有必要信息，包括误漏的原句，用户明确要求删除的除外。beats 逐句标注说明、铺垫、转折、情绪、承诺或收束。matches 逐个核对插镜与实际原词，指定对应 windows；无证据留人物。数组无内容填空数组。
"""

def target(brief):
 m=re.search(r'(?:总长|时长|控制在|控制到|控制|剪到|剪成|压缩到|做成|成片|目标|^)[约为在：: ]*(\d+(?:\.\d+)?)\s*(分钟|秒钟?|分)',brief)
 return float(m[1])*(60 if m[2].startswith('分') else 1) if m else 0

def norm(s):
 return re.sub(r'[^\w]','',s).lower()

def direct(d,seg,brief,locked,job):
 meta=d.get('director')
 verified=isinstance(meta,dict)
 meta=meta if verified else {}
 def rows(k):
  return meta[k] if isinstance(meta.get(k),list) else []
 def valid(i):return type(i)==int and 0<=i<len(seg)
 cuts={}
 for i,s,b in d['cuts']:
  if valid(i):cuts.setdefault(i,[i,str(s),b])
 fixes=[];warnings=[];goal=target(brief)
 if not verified:warnings.append('缺少导演标注，请人工复核选片与插镜')
 facts=[];cross=[];proofs={}
 caption_rows=[(i,v[1]) for i,v in cuts.items()]
 for v in rows('facts'):
  if not isinstance(v,list) or len(v)!=2 or not valid(v[0]) or not isinstance(v[1],str) or not norm(v[1]):
   warnings.append('信息点格式无效，请核对导演清单');continue
  i,key=v
  exact=craft.entails(key,seg[i][2]) or (i in cuts and craft.entails(key,cuts[i][1]))
  if not exact:
   proof=craft.evidence(meta,i,key,caption_rows)
   near=[(j,seg[j][2]) for j in range(max(0,i-4),min(len(seg),i+5))]
   if proof:proofs[key]=proof
   elif not any(craft.entails(key,s) for r in (caption_rows,near) for s in craft.windows(r,i)):
    warnings.append(f'原句 {i} 的「{key}」缺少相邻原话证据');continue
   cross.append(key)
  facts.append((i,key))
 beats=meta.get('beats',{})
 if not isinstance(beats,dict):beats={}
 def covered(key,skip=None):
  phrase=proofs.get(key,key)
  for rows in ([(j,cuts[j][1]) for j in cuts if j!=skip],[(j,seg[j][2]) for j in cuts if j!=skip]):
   if any(craft.entails(phrase,s) for _,s in rows):return True
   if key in cross and any(craft.entails(phrase,s) for s in craft.windows(rows)):return True
  return False
 if cuts and not locked:
  for g in rows('takes'):
   if not isinstance(g,list) or not g or not valid(g[0]) or g[0] not in cuts:continue
   winner=g[0];a=norm(seg[winner][2])
   for i in g[1:]:
    if not valid(i) or i==winner or i not in cuts:continue
    b=norm(seg[i][2])
    if len(b)>=5 and b in a and re.findall(r'\d+|不|仅|没|无|万|亿',a)==re.findall(r'\d+|不|仅|没|无|万|亿',b) and all(covered(k,i) for j,k in facts if j==i):
     del cuts[i];fixes.append(f'保留录次 {winner}，移除重复 {i}')
  for i,key in facts:
   if not covered(key):
    if key in cross:continue
    order=list(cuts)
    if order!=sorted(order):warnings.append(f'重排后请核对原句 {i} 的「{key}」');continue
    cuts[i]=[i,seg[i][2],0];cuts=dict(sorted(cuts.items()))
    fixes.append(f'补回原句 {i} 的「{key}」')
  for i in rows('optional'):
   if not goal or sum(seg[j][1]-seg[j][0] for j in cuts)<=goal:break
   if not valid(i) or i not in list(cuts)[1:-1] or beats.get(str(i))!='铺垫':continue
   if not facts or any(j==i or not covered(k,i) for j,k in facts) or re.search(r'\d|但是|因为|所以|如果|只有',seg[i][2]):continue
   del cuts[i];fixes.append(f'按时长移除铺垫 {i}')
 missing=[key for i,key in facts if not covered(key)]
 if not facts:warnings.append('未取得有效信息点清单')
 if missing:warnings.append('未覆盖：'+'、'.join(missing))
 (job/'导演复核.json').write_text(json.dumps(dict(cross=cross,proofs=proofs,target=goal,requested={str(i):b for i,s,b in cuts.values() if b},facts=facts,beats=beats,fixes=fixes,warnings=warnings,ids=list(cuts)),ensure_ascii=False),encoding='utf8')
 return list(cuts.values()),meta if verified and not locked else None

def match(meta,i,b,s,window):
 if meta is None:return True
 beats=meta.get('beats',{})
 if isinstance(beats,dict) and beats.get(str(i)) in ('转折','承诺','情绪','收束'):return False
 matches=meta.get('matches',{})
 v=matches.get(str(i)) if isinstance(matches,dict) else None
 return bool(isinstance(v,list) and len(v)==4 and v[:2]==[b,window[0]] and isinstance(v[2],str) and norm(v[2]) and norm(v[2]) in norm(s) and isinstance(v[3],str) and len(v[3].strip())>=2)
import subprocess as sp
from fractions import Fraction

def inspect(movie,ff):
 # Timestamps from demuxed packets, plus a full decode for corruption, black and silence.
 r=sp.run([ff,'-nostdin','-hide_banner','-nostats','-xerror','-i',movie,
  '-map','0:v:0','-map','0:a:0','-c','copy','-f','framecrc','-',
  '-map','0:v:0','-map','0:a:0','-vf','fps=4,scale=180:320,blackdetect=d=0.75:pic_th=0.96',
  '-af','silencedetect=n=-48dB:d=1.5','-f','null','-'],capture_output=True,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
 log=r.stderr.decode(errors='replace')
 if r.returncode:raise ValueError('成片解码失败或缺少音视频轨道')
 tb={int(i):float(Fraction(v)) for i,v in re.findall(r'#tb (\d+): (\d+/\d+)',r.stdout.decode(errors='replace'))}
 bounds=[[float('inf'),-float('inf')] for _ in range(2)]
 for line in r.stdout.splitlines():
  if line.startswith(b'#'):continue
  i,_,pts,dur=map(int,line.split(b',')[:4])
  bounds[i]=[min(bounds[i][0],pts*tb[i]),max(bounds[i][1],(pts+dur)*tb[i])]
 if any(b<=a for a,b in bounds):raise ValueError('成片存在空轨道')
 return bounds,re.findall(r'(?:black_start|silence_start):\s*[^\r\n]+',log)

def review(job,movie,ff,rendered=None):
 def read(p):return json.loads(p.read_text(encoding='utf8'))
 data=read(job/'导演复核.json')
 warnings=data['warnings'];fixes=data['fixes']
 execution=read(job/'执行.json')
 cuts=execution['cuts']
 duration=sum(z-a for a,z,*_ in cuts)
 target=data['target']
 if target and duration>target+.1:warnings.append('超过目标时长，已优先保留信息点')
 safe=movie.parent/'安全区.json'
 if safe.exists():
  changes=read(safe)
  if changes:fixes.append(f'已修正 {len(changes)} 条字幕的字号或位置')
 else:warnings.append('缺少字幕安全区记录')
 for pos,i in enumerate(data['ids']):
  if str(i) in data.get('requested',{}) and not cuts[pos][3]:
   fixes.append(f'原句 {i} 已撤下插镜，保留人物（匹配、节奏或用户限制）')
 lines=['映织 1.0.31 · 成片质量报告',f'预计 {duration:.2f} 秒，目标 {target or "不限"}','字幕安全区按 ASS 动效范围估算（720×1280）']
 style=movie.parent/'视觉设计.json'
 if style.is_file():
  visual=read(style)
  lines.extend(['字体搭配：'+'、'.join(r+' '+f for r,f in visual['fonts'].items() if f),'动效 '+visual['effect']+' · 重点色 #'+visual['color']])
  if visual['why']:lines.append('设计建议：'+visual['why'])
  for change in visual['changes']:
   (warnings if '请检查' in change else fixes).append(change)
 caption_text=''.join(block.split(chr(10),2)[-1].strip() for block in (job/'字幕.srt').read_text(encoding='utf8').split(chr(10)*2))
 lines.append('跨句或同义复核 '+str(len(data.get('cross',[])))+' 项。'+ '、'.join(data.get('cross',[])))
 look=read(job/'风格.json') if (job/'风格.json').exists() else {}
 lines.append(f"排版 {look.get('layout','居中')} · 人物运镜 {len(execution.get('camera',{}))} 处 · 配乐 {look.get('music','—')} · 音效组 {look.get('fx','—')}")
 ass_file=movie.parent/'titles.ass'
 if ass_file.exists():
  singles=[x.split('}',1)[-1] for x in ass_file.read_text(encoding='utf8').splitlines() if x.startswith('Dialogue: 0,') and len(x.split('}',1)[-1])==1]
  if singles:warnings.append('请复核单字字幕：'+'、'.join(singles))
 for i,key in data['facts']:
  phrase=data.get('proofs',{}).get(key,key)
  if not craft.entails(phrase,caption_text):warnings.append(f'原句 {i} 的「{key}」未在字幕中找到，请核对校字')
 lines.append('信息点：'+'、'.join(k for i,k in data['facts']))
 for pos,(a,z,s,b) in enumerate(cuts):
  if b:
   start,delay,span=execution['windows'][str(pos)]
   lines.append(f'第 {pos+1} 句「{s}」→ 素材 {b} 从 {start}s 取 {span}s，延迟 {delay}s')
   if rendered and rendered[pos][3]:
    t=sum(y-x for x,y,*_ in cuts[:pos])+delay+span/2
    error=check_shot(ff,movie,rendered[pos][3],t,start+span/2)
    if error is None or error>35:warnings.append(f'第 {pos+1} 句插镜中点比对异常，请检查 {t:.2f}s')
    else:lines.append(f'中点 {t:.2f}s 抽帧与素材相符，平均色差 {error:.1f}/255')
   if delay+span>z-a+.01 or pos==len(cuts)-1:warnings.append(f'第 {pos+1} 句插镜越界')
 fatal=''
 try:
  (v,a),events=inspect(movie,ff)
  delta=max(abs(v[i]-a[i]) for i in (0,1))
  lines.append(f'视频 {v[0]:.3f}–{v[1]:.3f}s，音频 {a[0]:.3f}–{a[1]:.3f}s，首尾最大偏差 {delta*1000:.0f}ms')
  if delta>.08:warnings.append('声画轨道首尾偏差超过 80ms')
  if abs(v[1]-duration)>.15:warnings.append('成片与剪辑计划时长不一致')
  warnings.extend(events)
 except ValueError as e:
  fatal=str(e);warnings.append(fatal)
 lines.insert(1,'未通过' if fatal else '需要人工复核' if warnings else '自动检查通过')
 lines+=['自动返修']+(fixes or ['无'])+['待复核']+(warnings or ['无'])+['轨道时间检查无法判断口型。插镜语义依据导演标注，交付前请试听并核对画面。']
 (job/'质量报告.txt').write_text('\n'.join(lines),encoding='utf8')
 if fatal:raise ValueError(fatal)
def sample(ff,path,t):
 return sp.check_output([ff,'-nostdin','-v','error','-ss',str(max(0,t)),'-i',path,
  '-frames:v','1','-vf','scale=180:320:force_original_aspect_ratio=increase,crop=180:320,crop=180:160:0:20,scale=18:16',
  '-pix_fmt','rgb24','-f','rawvideo','-'],stderr=sp.PIPE,timeout=30,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))

def check_shot(ff,movie,source,t,start):
 try:
  a=sample(ff,movie,t);b=sample(ff,source,start)
  if len(a)==len(b)==864:return sum(abs(x-y) for x,y in zip(a,b))/864
 except (sp.SubprocessError,OSError):pass
 return None
