from studio import *
import pyJianYingDraft as j
def export(args,out,ass):
 root=Path(os.getenv('JY_DRAFT_ROOT',str(ROOT/'剪映草稿'))).resolve()
 root.mkdir(parents=True,exist_ok=True)
 name=out.name;path=root/name
 project=j.DraftFolder(str(root)).create_draft(name,2160,3840,30)
 assets=path/'Resources';assets.mkdir(exist_ok=True)
 def copy(src):
  src=Path(src);dst=assets/src.name
  if not dst.exists():shutil.copy2(src,dst)
  return str(dst)
 def track(kind,label):return project.append_track(j.TrackSpec(getattr(j.TrackType,kind),label))
 def run(*xs):sp.run([ff,'-n','-v','error',*xs],check=True,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
 R=j.Timerange
 main=track('video','主画面')
 mat=j.VideoMaterial(copy(args.video));end=mat.duration
 project.add_segment(j.VideoSegment(mat,R(0,end),volume=0),main)
 if Path(args.audio).name=='口播配乐.wav':
  sounds=['人声','配乐']
  for label in sounds:copy(Path(args.audio).with_name(label+'.wav'))
 else:
  sounds=['混音'];run('-i',args.audio,'-vn','-ar','48000',assets/'混音.wav')
 for label in sounds:
  m=j.AudioMaterial(str(assets/(label+'.wav')))
  project.add_segment(j.AudioSegment(m,R(0,min(end,m.duration))),track('audio',label))
 if args.brand:
  import brand
  args.seconds=.45
  brand.render(args,out,f"scale=1080:1920,ass={out.as_posix()}/titles.ass:fontsdir=字体库,format=yuv420p")
  cover=assets/'封面.mp4'
  run('-i',out/'__BRAND__动态版.mp4','-an','-frames:v','1','-c:v','libx264','-crf','12',cover)
  if read(out/'包装来源.json')['cover'].get('mode')!='none':project.add_segment(j.VideoSegment(str(cover),R(0,33333),volume=0),track('video','首帧封面'))
  run('-i',cover,'-frames:v','1',path/'draft_cover.jpg')
  for name,times in brand.cues(args,out):
   file=copy(str(Path(args.srt).with_name(name)) if name.startswith(('fx','sound')) else next(p for p in read('学习中心/动态排版.json')['audio'] if Path(p).name==name))
   mat=j.AudioMaterial(file);tr=track('audio',name)
   for t in times:
    if t<end/1e6-.62:project.add_segment(j.AudioSegment(mat,R(round(t*1e6),min(mat.duration,620000)),volume=brand.sound_cfg['包装音量']),tr)
 layers=[];K=j.KeyframeProperty
 def ts(t):
  h,m,s=t.split(':');return round((3600*int(h)+60*int(m)+float(s))*1e6)
 for line in sorted([l for l in ass.splitlines() if l.startswith('Dialogue')],key=lambda l:ts(l.split(',')[1])):
  cols=line.split(',',9);a=ts(cols[1]);b=min(end,ts(cols[2]))
  if b-a<10000 or line.startswith('Dialogue: 5,'):continue
  if r'\p1' in cols[9]:continue
  tags,txt=cols[9].split('}',1);xy=re.search(r'\\(move|pos)\((.*?)\)',tags)[2].split(',')
  x,y=map(float,xy[2:4] if len(xy)>2 else xy)
  size=int(re.search(r'\\fs(\d+)',tags)[1])
  style=j.TextStyle(size=size*.145,bold=r'\b1' in tags,align=1,color=(.94,.81,.58) if '9CD0EF' in tags else (1.,1.,1.))
  rgb=bytes.fromhex(re.search(r'\\c&H([0-9A-F]{6})',tags)[1])[::-1]
  style.color=tuple(k/255 for k in rgb)
  serif='Source Han Serif' in tags
  seg=j.TextSegment(txt.replace(r'\N','\n'),R(a,b-a),font=j.FontType.思源粗宋 if serif else None,style=style,border=j.TextBorder(width=12),clip_settings=j.ClipSettings(transform_x=x/360-1,transform_y=1-y/640))
  if b-a>240000:
   if len(xy)>2 and xy[0]!=xy[2]:
    for t,z in [(0,float(xy[0])/360-1),(200000,x/360-1)]:seg.add_keyframe(K.position_x,t,z)
   elif r'\fscx' in tags:
    for t,z in [(0,int(re.search(r'\\fscx(\d+)',tags)[1])/100),(min(300000,b-a-1),1.)]:seg.add_keyframe(K.uniform_scale,t,z)
   elif r'\fad(' in tags:
    for t,z in [(0,0.),(125000,1.)]:seg.add_keyframe(K.alpha,t,z)
  n=next((i for i,(_,until) in enumerate(layers) if until<=a),len(layers))
  if n==len(layers):layers.append([track('text','字幕'+str(n+1)),0])
  project.add_segment(seg,layers[n][0]);layers[n][1]=b
 project.save()
 f=path/'draft_content.json'
 if not f.exists():f=path/'draft_info.json'
 data=read(f)
 import uuid
 data['id']=str(uuid.uuid4()).upper()
 dump(f,data)
 for t in data['tracks']:
  prev=0
  for seg in t['segments']:
   r=seg['target_timerange'];assert r['start']>=prev and r['duration']>0
   prev=r['start']+r['duration']
 for k in ['videos','audios']:
  for m in data['materials'][k]:assert Path(m['path']).is_file()
 dump(out/'草稿检查.json',dict(path=str(path),tracks=[[t['name'],len(t['segments'])] for t in data['tracks']]))
 dump(out/'基线.json',data)
 print(path)
 from portable import pack
 pack(path)

