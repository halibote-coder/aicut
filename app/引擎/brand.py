from studio import *
from voice_mix import cfg as sound_cfg
CUES=[('fast swish 1.wav',[]),('Pop 1.wav',[])]
def cues(args,out):
 groups=[[],[]];last=-5
 for a,b,txt,role,font,mode,size in sorted(read(out/'分镜.json')['events']):
  if role in ('标题','重点','结尾') and a-last>=3 and b-a>.55:
   groups[int(mode=='pop')].append(round(max(0,a-.08),3));last=a
 if Path(args.audio).name=='口播配乐.wav' and not any(groups):
  groups[0].append(.12)
 f=Path(args.srt).with_name('风格.json')
 if f.exists():
  fx=read(f)['fx']
  return [(read(f).get('sounds',['fx%d.wav'%fx,'fx%d.wav'%(fx+2)])[i],v) for i,v in enumerate(groups) if v and fx>=0]
 return [(CUES[i][0],v) for i,v in enumerate(groups) if v]
def package(args,out,ass,plan):
 cfg=read(Path('客户')/args.client/'封面.json')
 state=Path(args.srt).with_name('state.json')
 mode=read(state).get('mode','auto') if state.exists() else 'auto'
 cfg['mode']=mode
 cfg['title']=args.title or '精彩分享';cfg['subtitle']=args.subtitle or '本期看点'
 for key in ['logo','logoTime','logoCrop']:cfg.pop(key,None)
 lookfile=state.with_name('风格.json')
 look=read(lookfile) if lookfile.exists() else {}
 lib=read('学习中心/动态排版.json')
 motion={}
 for k,r in lib['presets'].items():
  label=k.split('\\')[-3]
  if label in ['三字叠加','多字出现3','侧面四字','举例说明2'] and '思源粗宋' in r['fonts']:
   for n,d,t in r['motion']:
    if t=='in' and d:motion[n]=int(d/1000)
 result=[];idx=0
 for line in ass.splitlines():
  if line.startswith('Dialogue: 0,'):
   a,b,text,role,font,mode,size=plan[idx];idx+=1
   if role in ['标题','重点','结尾']:
    if not look and r'\b1\fs' in line:
     line=line.replace('\\fn'+font+'\\b1',r'\fnSource Han Serif CN Heavy\b0')
     plan[idx-1][4]='Source Han Serif CN Heavy'
    coords=re.search(r'\\(?:move|pos)\(([^)]+)\)',line)[1].split(',')
    x,y=map(int,coords[2:4] if len(coords)>2 else coords)
    if mode=='vert':fx=fr'\pos({x},{y})\fad(230,90)'
    elif role=='结尾' or mode=='pop':
     dur=motion.get('缩小 II',300)
     fx=fr'\pos({x},{y})\fscx134\fscy134\blur6\t(0,{dur},0.5,\fscx100\fscy100\blur0)\fad(60,80)'
    elif role=='标题':
     fx=fr'\pos({x},{y})\frz-9\fscx80\fscy80\t(0,300,0.6,\frz0\fscx100\fscy100)\fad(50,65)'
    else:
     dur=min(350,motion.get('向右滑动',300))
     fx=fr'\move({x-148},{y},{x},{y},0,{dur})\blur7\t(0,{dur},\blur0)\fad(95,85)'
    if look:
     effect=look['effect'];dur=min(look['duration'],max(80,int((b-a)*520)))
     fx=fr'\pos({x},{y})'
     if effect=='向右露出':
      margin=44+(size+2)*len(text)//2
      start=max(margin,x-86)
      if x-start<28:fx=fr'\pos({x},{y})\fscx82\fscy82\t(0,{dur},\fscx100\fscy100)\fad(60,65)'
      else:fx=fr'\move({start},{y},{x},{y},0,{dur})\fad(65,65)'
     elif effect=='渐显':fx+=fr'\fad({dur},65)'
     elif effect!='静态':
      scale={'弹入':72,'放大':82,'生长':92}.get(effect,124)
      fx+=fr'\fscx{scale}\fscy{scale}\t(0,{dur},0.6,\fscx100\fscy100)\fad(42,65)'
      if effect=='弹入':fx+=fr'\t({dur},{dur+65},\fscx106\fscy106)\t({dur+65},{dur+145},\fscx100\fscy100)'
     plan[idx-1][5]='pop' if effect in ['弹入','放大','缩小 II'] else 'slide'
    line=line.split('{')[0]+'{'+fx+r'\fn'+line.split(r'\fn',1)[1]
    line=line.replace(r'\fad(48,70)','')
   if a==0 and cfg['mode']!='none':line=line.replace('0:00:00.00','0:00:00.04',1)
  if look.get('effect')=='静态':line=line.replace(r'\fad(48,70)','')
  result.append(line)
 if cfg['mode'] in ('direct','none'):
  dump(out/'包装来源.json',dict(cover=cfg,title=args.title,subtitle=args.subtitle,motion=motion))
  return '\n'.join(result)+'\n'
 def clean(s):return re.sub(r'[{}\\\r\n]','',s)[:12]
 title=clean(args.title or '精彩分享');sub=clean(args.subtitle or '本期看点')
 def cover_face(subline,font,bold):
  face=getattr(args,'cover_fonts',{}).get('注释' if subline else '标题')
  if not face:return font,bold
  return face['family'],face['weight'] if face['weight']!=400 else 0
 def txt(y,sz,s,b):
  font,b=cover_face(not b,'Microsoft YaHei',b)
  return fr'Dialogue: 5,0:00:00.00,0:00:00.03,M,,0,0,0,,{{\an4\pos(102,{y})\fn{font}\b{b}\fs{min(sz,int(570/sum(0.55 if c.isascii() else 1 for c in s)))}\bord1\shad3\c&HFFFFFF&}}{s}'
 result.extend([txt(973,82,title,1),txt(1076,53,sub,0),r'Dialogue: 4,0:00:00.00,0:00:00.03,M,,0,0,0,,{\an7\pos(79,895)\p1\bord0\shad0\c&HFFFFFF&}m 0 0 l 64 0 64 14 14 14 14 116 0 116'])
 match=Path(args.srt).with_name('参考匹配.json')
 if match.is_file():
  st=read(match);cfg['reference']=st
  result=result[:-3]
  for text,subline in [(title,False),(sub,True)]:
   x=360 if st['center'] else st['x'];anchor=5 if st['center'] else 4
   y=st['sy' if subline else 'y'];font=st['subfont' if subline else 'font']
   width=660 if st['center'] else 685-x
   size=min(st['subsize' if subline else 'size'],int(width/max(1,sum(.55 if c.isascii() else 1 for c in text))))
   color=st['subcolor' if subline else 'color'];color=color[4:]+color[2:4]+color[:2]
   bold=int(not subline and st['bold'])
   font,bold=cover_face(subline,font,bold)
   result.append(fr'Dialogue: 5,0:00:00.00,0:00:00.03,M,,0,0,0,,{{\an{anchor}\pos({x},{y})\fn{font}\b{bold}\fs{size}\bord1\shad3\c&H{color}&}}{text}')
 dump(out/'包装来源.json',dict(cover=cfg,title=title,subtitle=sub,motion=motion))
 return '\n'.join(result)+'\n'
def render(args,out,vf):
 cfg=read(out/'包装来源.json')['cover'];lib=read('学习中心/动态排版.json')
 cmd=[ff,'-n','-v','error','-filter_complex_threads','3','-i',args.video,'-i',args.audio,'-t',str(cfg['frame']+0.04),'-i',args.video]
 if 'reference' in cfg:
  cmd[cmd.index(args.video,cmd.index(args.audio,8)+1)]=str(Path(args.srt).with_name('封面人物.png'))
 g="[2:v]scale=1080:1920,reverse,trim=end_frame=1,setpts=PTS-STARTPTS,setsar=1,format=yuv420p[photo];"
 g+="color=c=0x4296e9:s=1080x1920:r=30:d=0.04,format=yuva420p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='220*clip((Y-1120)/500,0,1)'[blue];[photo][blue]overlay,setsar=1,settb=1/30,setpts=0[cover];"
 g+="[0:v]fps=30,scale=1080:1920,setsar=1,settb=1/30,setpts=N[base];[base][cover]overlay=enable='eq(n,0)':repeatlast=1,settb=1/30,setpts=N,"+vf+"[v];"
 mode=cfg.get('mode')
 if mode in ('direct','brand','none'):
  cmd=cmd[:10]
  g='[0:v]fps=30,scale=1080:1920,setsar=1,settb=1/30,setpts=N'
  if mode!='none':
   cmd+=['-i',str(Path(args.srt).with_name('参考封面.jpg'))]
   g+='[main];[2:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,format=yuv420p'
   if mode=='brand':
    g+='[photo];'
    g+="color=c=0x4296e9:s=1080x1920:r=30:d=0.04,format=yuva420p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='220*clip((Y-1120)/500,0,1)'[blue];[photo][blue]overlay"
   g+="[poster];[main][poster]overlay=enable='eq(n,0)':repeatlast=1,settb=1/30,setpts=N"
  g+=','+vf+'[v];'
 first=sum(x=='-i' for x in cmd)
 layers=['[1:a]']
 for i,(name,times) in enumerate(cues(args,out)):
  src=Path(args.srt).with_name(name) if name.startswith(('fx','sound')) else next(s for s in lib['audio'] if Path(s).name==name);cmd+=['-i',src]
  g+=f'[{first+i}:a]atrim=duration=0.62,asetpts=PTS-STARTPTS,afade=out:st=0.46:d=0.15,volume={sound_cfg["包装音量"]},asplit={len(times)}'+''.join(f'[x{i}{j}]' for j in range(len(times)))+';'
  for j,t in enumerate(times):
   g+=f'[x{i}{j}]adelay={int(1000*t)}:all=1[a{i}{j}];';layers.append(f'[a{i}{j}]')
 g+=''.join(layers)+f'amix=inputs={len(layers)}:normalize=0:duration=first,alimiter=limit=0.96:level=false:latency=1[a]'
 cmd+=['-filter_complex',g,'-map','[v]','-map','[a]','-threads','4','-c:v','libx264','-preset','veryfast','-crf','17','-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709','-c:a','aac','-b:a','192k','-movflags','+faststart','-shortest']
 if args.seconds:cmd+=['-t',str(args.seconds)]
 sp.run(cmd+[str(out/'__BRAND__动态版.mp4')],check=True,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))


