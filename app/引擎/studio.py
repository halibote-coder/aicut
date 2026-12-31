from learn import *
from fonts import inventory
import re,argparse
def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def safe_titles(ass,plan):
 # ASS is authored in 720x1280. Bound both endpoints and maximum scale.
 result=[];changes=[];idx=0
 for line in ass.splitlines():
  if line.startswith('Dialogue: 0,'):
   event=plan[idx];idx+=1
   pos=re.search(r'\\(move|pos)\(([^)]+)\)',line)
   size=re.search(r'\\fs(\d+)',line)
   if pos and size:
    coords=pos[2].split(',')
    rows=line.split('}',1)[1].split(r'\N')
    scale=max([100]+[int(v) for v in re.findall(r'\\fsc[xy](\d+)',line)])/100
    cols=max(1,max(map(len,rows)))
    tilt=.29 if r'\frz' in line else 0
    width=cols+tilt*len(rows);height=len(rows)*1.2+tilt*cols
    fs=min(int(size[1]),int(min(628/width,1030/height)/scale)-2)
    fs=max(1,fs)
    dx=int((fs+2)*scale*width/2)+42;dy=int((fs+2)*scale*height/2)+5
    for k in range(4 if pos[1]=='move' else 2):
     lo,hi=(dx,720-dx) if k%2==0 else (70+dy,1120-dy)
     coords[k]=str(max(lo,min(hi,int(coords[k]))))
    new=line.replace(pos[0],chr(92)+pos[1]+'('+','.join(coords)+')').replace(size[0],r'\fs'+str(fs))
    if new!=line:
     changes.append(idx);event[6]=fs;line=new
  result.append(line)
 return '\n'.join(result)+'\n',changes

def profile(client,version=None):
 if version==0:return 0,read('模板/电影金.json')
 d=db()
 r=d.execute("SELECT id,params FROM revisions WHERE client=? "+("AND id=?" if version else "ORDER BY id DESC LIMIT 1"),(client,version) if version else (client,)).fetchone()
 if version and not r:raise ValueError('版本不存在')
 return (r[0],json.loads(r[1])) if r else (0,read('模板/电影金.json'))
def update(client,note,changes,base=None):
 parent,p=profile(client,base)
 for k,v in changes.items():
  if k=='original_color' and isinstance(v,bool):
   p[k]=v
   continue
  if k=='rules' and isinstance(v,dict):
   p[k]=v
   continue
  if k not in ('scale','contrast','saturation','pace') or not .65<=v<=1.4:raise ValueError(k)
  p[k]=v
 with db() as d:
  row=d.execute('INSERT INTO revisions(client,parent,note,params) VALUES(?,?,?,?)',(client,parent,note,json.dumps(p,ensure_ascii=False)))
 return row.lastrowid
def parse(path):
 blocks=re.split(r'\n\s*\n',Path(path).read_text(encoding='utf-8-sig').strip())
 def sec(t):
  h,m,s=re.split(':',t.replace(',','.'));return int(h)*3600+int(m)*60+float(s)
 for block in blocks:
  line=block.splitlines()
  a,b=map(sec,line[1].split(' --> '))
  if b<=a:raise ValueError(block)
  yield a,b,''.join(line[2:])
def stamp(t):
 v=round(t*100);return f'{v//360000}:{v//6000%60:02d}:{v//100%60:02d}.{v%100:02d}'
def design(rows,p,ref,names):
 ass="""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
ScaledBorderAndShadow: yes
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: M,Microsoft YaHei,56,&H00FFFFFF,&H00FFFFFF,&H6014110E,&H650D0A08,-1,0,0,0,100,100,1,0,1,1.6,3,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
 base=int(max(.59,min(.68,ref['gold_y']))*1280)
 if ref.get('ocr_y'):base=int(.6*base+.4*1280*max(.55,min(.71,ref['ocr_y'])))
 if p.get('look'):base=max(730,min(934,base+p['look']['offset']))
 gap=max(1.25,min(4,ref['shot']*.7))/p['pace'];last=-10
 plan=[]
 layout=(p.get('look') or {}).get('layout','居中')
 def add(a,b,txt,x,y,size,role,move='up',gold=False):
  nonlocal ass
  txt=txt.replace('{','').replace('}','').replace('\\','')
  font=names.get(p['fonts'][role]) or ('KaiTi' if role=='结尾' else 'SimSun' if role=='重点' else 'Microsoft YaHei')
  weight=size*p['scale']
  if layout in ('左栏','右栏','错层'):
   accent=role in ('标题','重点','结尾')
   size=max(10,min(int(weight),(550 if accent else 574)//max(1,len(txt))-2))
   half=(size+2)*len(txt)//2
   if layout=='左栏':x=68+half
   elif layout=='右栏':x=652-half
   elif role=='注释':x=76+half
   elif accent:x=644-half
   else:x=360
  else:size=int(min(weight,(2*min(x,720-x)-32)/max(1,len(txt))))
  col=p['gold'][4:]+p['gold'][2:4]+p['gold'][:2] if gold else 'F9FCFF'
  rule=p.get('rules',{}).get(txt.replace(r'\N','\n'))
  if rule:
   rgb=rule['color'];col=rgb[4:]+rgb[2:4]+rgb[:2]
   size=max(18,min(rule['size'],640//max(1,len(txt))))
   pad=min(355,20+size*len(txt)//2)
   x=max(pad,min(720-pad,rule['x']));y=max(85,min(1170,rule['y']))
  pos=fr'\move({x},{y+24},{x},{y},0,160)'
  if move=='slide':pos=fr'\move({x+205},{y},{x},{y},0,166)\blur9\t(0,190,\blur0)'
  if move=='pop':pos=fr'\pos({x},{y})\fscx75\fscy75\t(0,120,\fscx107\fscy107)\t(120,240,\fscx100\fscy100)'
  if move=='turn':pos=fr'\pos({x},{y})\frz-16\t(0,210,\frz0)'
  if move=='vert':txt=r'\N'.join(txt)
  look=p.get('look')
  if look:
   if role in ('重点','标题','结尾'):font=look['font'];col=look['color'][4:]+look['color'][2:4]+look['color'][:2]
   elif look.get('body'):font=look['body']
   elif look['theme']=='温暖':font='Microsoft YaHei Light'
   if look['effect']=='静态':pos=fr'\pos({x},{y})'
  bold=0 if role=='注释' else 1
  key=p['fonts'][role]
  source=getattr(names,'sources',{}).get(key)
  if source and not (p.get('look') or {}).get('explicitFont'):
   font=names[key]
   bold=source['weight'] if source['weight']!=400 else 0
  ass+=fr'Dialogue: 0,{stamp(a)},{stamp(b)},M,,0,0,0,,{{{pos}\fn{font}\b{bold}\fs{size}\c&H{col}&\fad(48,70)}}{txt}'+'\n'
  if role in ('重点','标题','结尾') and size>=85 and move!='vert' and (not look or look['effect']!='静态'):
   right=min(640,x+int(size*len(txt)*.42));left=max(80,2*x-right)
   ass+=fr'Dialogue: 1,{stamp(a+.08)},{stamp(b)},M,,0,0,0,,{{\an7\pos({left},{int(y+size*.6)})\p1\bord0\shad0\c&H{col}&\fscx1\t(0,310,\fscx100)\fad(60,110)}}m 0 0 l {right-left} 0 {right-left} 3 0 3'+'\n'
  plan.append([round(a,3),b,txt,role,font,move,size])
 for i,(a,b,s) in enumerate(rows):
  k=next((v for v in sorted(p['keywords'],key=len,reverse=True) if s.endswith(v)),None)
  focus=next((word for word in p.get('focus',[]) if word in s),None)
  if focus and b-a>=.65 and a-last>=1.2:
   before,_,after=s.partition(focus)
   if len(before)==1:focus=before+focus;before=''
   if len(after)==1:focus+=after;after=''
   if before:add(a,b,before,360,base-165,48,'注释')
   add(a+.09,b,focus,360,base-32,108,'结尾' if i==len(rows)-1 else '重点','pop',True)
   if after:add(a,b,after,360,base+110,48,'正文')
   last=a
  elif re.fullmatch(r'(告别了|迎来了|在)?20\d\d',s):
   if len(s[:-4])>=2:add(a,b,s[:-4],245,base-180,59,'注释')
   add(a+.1,b,s if len(s)==5 else s[-4:],375,base-25,151,'标题','slide' if i else 'turn',i!=0)
  elif k and a-last>=gap and b-a>.75:
   last=a;pre=s[:-len(k)]
   if len(pre)==1:k=pre+k;pre=''
   if pre:add(a,b,pre,305,base-162,50,'注释')
   add(a+(.16 if pre else 0),b,k,360,base-22,105,'结尾' if i==len(rows)-1 else '重点','slide' if pre else 'pop',True)
  else:
   if len(s)>13:
    mid=len(s)//2;add(a,b,s[:mid],360,base-72,52,'正文');s=s[mid:]
   add(a,b,s,360,base,56,'正文')
 return ass,plan
def render(args):
 client=args.client;home=Path('客户')/client
 ref=read(home/'参考片分析.json')['median']
 if (home/'文字轨迹.json').exists():
  o=read(home/'文字轨迹.json')
  if o['count']>=12:ref['ocr_y']=o['y']
 rev,p=profile(client)
 if p.get('original_color') and Path(args.video).resolve()==ROOT/'客户/__BRAND__/clean.mp4':
  args.video='客户/__BRAND__/natural.mp4'
 names=inventory()
 missing=[k for k in names if k not in names.sources]
 if args.strict and missing:raise ValueError('缺少字体 '+str(missing))
 rows=list(parse(args.srt))
 focusfile=Path(args.srt).with_name('重点.json')
 if focusfile.exists():
  p=dict(p,focus=read(focusfile))
 lookfile=Path(args.srt).with_name('风格.json')
 if lookfile.exists():
  look=read(lookfile)
  p=dict(p,look=look,gold=look['color'],scale=p['scale']*look['scale'])
 from fonts import apply_faces,ROLES
 checks=apply_faces(names,p.get('look') or {},rows,args.title or '',args.subtitle or '')
 ass,plan=design(rows,p,ref,names)

 out=Path('输出')/(client+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns()%100000))
 if getattr(args,'delivery',''):
  if not re.fullmatch(r'[\w-]{1,32}-\d{8}-\d{6}-\d{3}',args.delivery):raise ValueError('无效的成品目录名')
  parent=Path('工作台/任务')/Path(args.srt).parent.name/'草稿渲染' if args.draft else Path('输出')
  if args.draft and not re.fullmatch('[0-9a-f]{18}',Path(args.srt).parent.name):raise ValueError('无效任务')
  out=parent/args.delivery
 out.mkdir(parents=True)
 if p.get('look',{}).get('typefaces'):
  dump(out/'视觉设计.json',dict(fonts={r:names.sources.get(k,{}).get('label') or names[k] for r,k in ROLES.items()},changes=checks,why=p['look'].get('designWhy',''),effect=p['look']['effect'],color=p['look']['color']))
 if args.brand:
  import brand
  args.cover_fonts={role:names.sources[k] for role,k in [('标题','咏宏体'),('注释','细体')] if k in names.sources}
  ass=brand.package(args,out,ass,plan)
 if args.brand:
  ass,changes=safe_titles(ass,plan)
  dump(out/'安全区.json',changes)
 (out/'titles.ass').write_text(ass,encoding='utf8')
 dump(out/'分镜.json',dict(client=client,revision=rev,params=p,reference=ref,missing=missing,events=plan))
 print(out,flush=True)
 if args.draft:
  from draft import export
  return export(args,out,ass)
 if args.plan:return
 w=args.width;h=w*16//9
 c=p['contrast']+max(-.04,min(.04,(ref['contrast']-56)/220))
 shade='0'
 vf=f"eq=contrast={c}:saturation={p['saturation']},curves=master='0/0.028 0.23/0.19 0.60/0.60 0.91/0.89 1/0.956',colorbalance=rs=-0.026:bs=0.033:rh=0.014:bh=-0.015,vignette=PI/7,scale={w}:{h}:flags=lanczos,setsar=1,drawbox=c=black@0.31:t=fill:enable='{shade}',ass={out.as_posix()}/titles.ass:fontsdir=字体库,format=yuv420p"
 if p.get('original_color'):
  vf=f"scale={w}:{h}:flags=lanczos,setsar=1,ass={out.as_posix()}/titles.ass:fontsdir=字体库,format=yuv420p"
 if args.brand:return brand.render(args,out,vf)
 cmd=[ff,'-n','-loglevel','error','-filter_threads','3','-i',args.video,'-i',args.audio,'-map','0:v','-map','1:a','-vf',vf,'-c:v','libx264','-threads','4','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709','-c:a','aac','-b:a','192k','-movflags','+faststart','-shortest']
 if args.seconds:cmd+=['-t',str(args.seconds)]
 sp.run(cmd+[str(out/'电影金.mp4')],check=True,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('--client',default='__BRAND__')
 parser.add_argument('--srt',required=True)
 parser.add_argument('--video',required=True)
 parser.add_argument('--audio',required=True)
 parser.add_argument('--seconds',type=float)
 parser.add_argument('--width',type=int,choices=[720,1080,2160],default=2160)
 parser.add_argument('--brand',action='store_true')
 parser.add_argument('--title')
 parser.add_argument('--subtitle')
 parser.add_argument('--delivery',default='')
 parser.add_argument('--draft',action='store_true')
 parser.add_argument('--plan',action='store_true')
 parser.add_argument('--strict',action='store_true')
 parser.add_argument('--feedback')
 parser.add_argument('--base',type=int)
 parser.add_argument('--set',default='{}')
 parser.add_argument('--history',action='store_true')
 args=parser.parse_args()
 if not re.fullmatch(r'[\w-]+',args.client):parser.error('客户名无效')
 if args.history:print(db().execute('SELECT id,parent,note FROM revisions WHERE client=?',(args.client,)).fetchall())
 elif args.feedback:print(update(args.client,args.feedback,json.loads(args.set),args.base))
 else:render(args)





