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
 from customer_identity import read
 from project_memory import related
 looks=[]
 if not previous and not re.search('忽略历史|恢复默认|重新随机|不参考历史|沿用原|保持原',brief):
  for p,r,same in related(job):
   look=read(p/'风格.json')
   if look:looks.append(look)
   if len(looks)==2:break
 last=dict(looks[0],previous=looks[1] if len(looks)>1 else {}) if looks else {}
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
 return look
