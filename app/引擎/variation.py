import random,re,json
from pathlib import Path
PACK=None
def data(name):
 if PACK is None:return (Path(__file__).resolve().parents[2]/'pack'/name).read_bytes()
 import base64
 return base64.b64decode(PACK[name])
def choose(job,brief,title,decision,previous):
 rng=random.SystemRandom()
 options={'温暖':(0,'KaiTi','FFDA94',['渐显','生长']),'商务':(1,'Source Han Serif CN Heavy','92DBFF',['向右露出','缩小 II']),'活力':(2,'Microsoft YaHei','FFCF55',['弹入','放大'])}
 old=previous or {}
 _,recent=files_for(job)
 try:last=json.loads(recent.read_text('utf8'))
 except (ValueError,OSError):last={}
 def pick(items,k):
  recent=[last.get(k),last.get('previous',{}).get(k)]
  return rng.choice([v for v in items if v not in recent] or [v for v in items if v!=recent[0]] or items)
 mood=next((k for k,rx in [('温暖','温暖|温柔|柔和|舒缓|治愈'),('商务','商务|科技|严肃|专业'),('活力','活力|欢快|轻快|动感')] if re.search(rx,brief)),None)
 hint=decision.get('mood')
 theme=mood or old.get('theme') or (hint if hint in list(options) and hint not in (last.get('theme'),last.get('previous',{}).get('theme')) else pick(list(options),'theme'))
 track,font,color,effects=options[theme]
 def value(key,default,choices):
  return next((v for rx,v in choices if re.search(rx,brief,re.I)),old.get(key,default) if not mood else default)
 music=value('music',pick([track,track,3,(track+1)%3,(track+2)%3],'music') if not mood else track,[('(?:不要|去掉|无|关闭|取消|不用|不加)(?:背景)?(?:音乐|配乐|BGM)|纯人声',-1),('钢琴|吉他',0),('电子',1),('马林巴',2)])
 fx=value('fx',pick([0,1,2,3,4],'fx'),[('不要音效|无音效|关闭音效|去掉音效|纯人声',-1)])
 face=value('font',font,[('宋体|粗宋','Source Han Serif CN Heavy'),('楷体','KaiTi'),('黑体|粗体','Microsoft YaHei'),('细体','Microsoft YaHei Light')])
 tint=value('color',color,[('白色|白字','FFFFFF'),('黄色|金色','FFCF55'),('蓝色','92DBFF'),('红色','FF6559')])
 effect=value('effect',pick(effects,'effect'),[('静态|不要动效|无动效|不要动画|不要特效','静态'),('淡入|渐显','渐显'),('弹入|弹跳','弹入'),('滑入|平移','向右露出'),('字幕放大|放大入场','放大')])
 rows=json.loads(data('layout.json'))
 matches=[(i,t) for i,(fonts,motions,positions) in enumerate(rows) for n,t in motions if n==effect and 100<=t<=600]
 idx,dur=rng.choice(matches or [(None,200)])
 if old.get('effect')==effect:idx,dur=old['preset'],old['duration']
 look=dict(theme=theme,music=music,fx=fx,font=face,color=tint,effect=effect,preset=idx,duration=dur,scale=value('scale',{'活力':1.06,'商务':1,'温暖':.94}[theme],[('小字|字幕小',.85),('大字|字幕大',1.12)]))
 positions=rows[idx][2] if idx is not None else []
 look['offset']=int(max(-64,min(64,-640*positions[0][1]))) if positions else 0
 look['sourceFonts']=rows[idx][0] if idx is not None else []
 look['body']=value('body','',[('宋体|粗宋|楷体|黑体|粗体|细体',face)])
 if previous and re.search('换.*音乐|换.*配乐',brief) and music==old.get('music') and music>=0:look['music']=(music+1)%3
 if any(k in brief for k in ('咏宏体','江湖体','知新体')):
  from fonts import inventory
  for k,f in inventory().items():
   if k in brief and f:look['font']=look['body']=f;break
 if look['music']>=0:(job/'music.mp3').write_bytes(data('music%d.mp3'%look['music']))
 if fx>=0:
  pairs=[['fx0.wav','fx2.wav'],['fx1.wav','fx3.wav'],['sounddef459.mp3','sound82e224.mp3'],['soundd6f706.mp3','sounda09949.mp3'],['sounda36327.mp3','soundfd8b75.mp3']]
  look['sounds']=pairs[fx]
  for name in pairs[fx]:(job/name).write_bytes(data(name))
 (job/'风格.json').write_text(json.dumps(look,ensure_ascii=False),encoding='utf8')
 if not previous:
  recent.write_text(json.dumps(dict(look,previous={k:last.get(k) for k in ['theme','music','fx']}),ensure_ascii=False),encoding='utf8')
 return look
# Store only normalized editing choices, never free-form client text.
import hashlib
RULES=[
 [('温暖|温柔|舒缓|治愈','温暖'),('商务|科技|严肃','商务'),('活力|轻快|欢快','活力')],
 [('不要音乐|不要背景音乐|无配乐|无音乐|纯人声|去掉配乐','不要音乐'),('钢琴|吉他','钢琴'),('电子音乐|电子配乐','电子'),('音乐|配乐|bgm','')],
 [('不要音效|无音效|纯人声|关闭音效','无音效'),('音效','')],
 [(x,x) for x in ['楷体','宋体','黑体','细体','江湖体','知新体','咏宏体','粗体']]+[('字体','')],
 [(x,x) for x in ['白字','白色','黄色','金色','红色','蓝色']]+[('字色|字幕颜色','')],
 [('静态|无动效|不要动效','静态'),('渐显|淡入','渐显'),('弹入|弹跳','弹入'),('滑入','滑入'),('动效|动画','')],
 [('小字|字幕小','小字'),('大字|字幕大','大字'),('字号','')],
 [('固定镜头|不要推拉|不要缩放','固定镜头'),('推拉|缩放','推拉'),('推近|拉近','推近'),('拉远','拉远'),('镜头|放大|缩小','')],
 [('不要插镜|纯口播|不要产品镜头','不要插镜'),('多穿插|多插镜','多穿插产品镜头'),('插镜|产品镜头','')],
 [('节奏快|紧凑','节奏紧凑'),('节奏慢|舒缓|保留停顿','节奏舒缓'),('节奏','')]]
def prefs(text):
 return {str(i):next(v for rx,v in group if re.search(rx,text,re.I)) for i,group in enumerate(RULES) if any(re.search(rx,text,re.I) for rx,v in group)}
def files_for(job):
 state=job/'state.json'
 key=json.loads(state.read_text('utf8')).get('profile','') if state.exists() else ''
 tag=hashlib.sha256(key.encode()).hexdigest()[:24]
 return job.parent/('prefs-'+tag+'.json'),job.parent/('last-'+tag+'.json')
def history(job,brief,save=False):
 path,_=files_for(job)
 try:db=json.loads(path.read_text('utf8'))
 except (OSError,ValueError):db={}
 if save:
  if re.search('仅本次|这次只|仅这次|不记住|不要记住',brief):return
  for k,v in prefs(brief).items():
   count=db.get(k,{}).get('count',0) if db.get(k,{}).get('value')==v else 0
   db[k]=dict(value=v,count=count+1,sticky=bool(re.search('以后|默认|每次|今后|一直|记住',brief)) or db.get(k,{}).get('sticky',False) and count>0)
  temp=path.with_suffix('.tmp');temp.write_text(json.dumps(db,ensure_ascii=False),encoding='utf8');temp.replace(path)
  return
 current=prefs(brief)
 if re.search('忽略历史|重新随机|恢复默认',brief):return ''
 return '。'.join(v['value'] for k,v in db.items() if k not in current and v['value'] and (v['count']>=2 or v['sticky']))
