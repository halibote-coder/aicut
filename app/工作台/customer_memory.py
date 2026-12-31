import json,re
# Store only normalized editing choices, never free-form client text.
from customer_identity import read, write, record, completed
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

def history(job,brief,save=False):
 item=record(job)
 if not item.get('trusted') or (job/'隔离记忆').exists():return ''
 if save:
  if re.search('不记住|不要记住|忽略历史|恢复默认',brief):return ''
  values={};sticky=set();scope='ordinary'
  for clause in re.split('[，,。！？；;\\n]',brief):
   if re.search('仅本次|本次|这条|这次|本条',clause):scope='local'
   elif re.search('以后|默认|每次|今后|一直|记住',clause):scope='sticky'
   if scope=='local':continue
   for k,v in prefs(clause).items():
    if not v:continue
    values[k]=v
    if scope=='sticky':sticky.add(k)
  if values:write(job/'记忆事件.json',dict(values=dict(sorted(values.items())),stickyKeys=sorted(sticky)))
  return ''
 if re.search('忽略历史|重新随机|恢复默认|不参考历史',brief):return ''
 current=prefs(brief)
 db={}
 entries=sorted(completed(job.parent),key=lambda pair:(read(pair[0]/'state.json').get('queuedAt',0),pair[0].name))
 for other,r in entries:
  if other==job or r['profile']!=item['profile']:continue
  event=read(other/'记忆事件.json')
  family=r.get('main') or read(other/'state.json').get('family') or other.name
  for k,v in event.get('values',{}).items():
   if not v:continue
   if k not in db or db[k][0]!=v:db[k]=(v,set())
   db[k][1].add(family)
   if event.get('sticky') or k in event.get('stickyKeys',[]):db[k][1].add('*')
 return '。'.join(v for k,(v,ids) in db.items() if k not in current and ('*' in ids or len(ids)>=2))
