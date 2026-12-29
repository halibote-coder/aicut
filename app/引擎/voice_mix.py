from learn import ROOT,np,ff,sp,json
cfg=json.loads((ROOT/'客户/__BRAND__/声音.json').read_text(encoding='utf8'))
rate=48000
def web_mix(video):
 job=video.parent
 bed=job/'music.mp3' if (job/'music.mp3').exists() else ROOT/'二稿/bed0.wav'
 if not bed.is_file():
  from variation import data
  bed=job/'music.mp3'
  bed.write_bytes(data('music0.mp3'))
 v=decode(video).copy()
 rms=float(v.std())
 if rms<1e-5:raise ValueError('初剪人声为空，请检查口播音轨')
 v*=min(8,0.105/rms)
 save(job/'人声.wav',v)
 del v
 music=steady(decode(bed,'highpass=f=54'))
 n=len(decode(job/'人声.wav'))
 overlap=min(rate*2,len(music)//4)
 if not overlap:raise ValueError('__BRAND__配乐为空')
 b=np.empty((n,2),np.float32)
 pos=min(n,len(music))
 b[:pos]=music[:pos]
 fade=np.linspace(0,np.pi/2,overlap)[:,None]
 while pos<n:
  b[pos-overlap:pos]=b[pos-overlap:pos]*np.cos(fade)+music[:overlap]*np.sin(fade)
  size=min(n-pos,len(music)-overlap)
  b[pos:pos+size]=music[overlap:overlap+size]
  pos+=size
 head=min(n//4,9600);tail=min(n//4,72000)
 b[:head]*=np.linspace(0,1,head)[:,None]
 b[-tail:]*=np.linspace(1,0,tail)[:,None]
 if (job/'风格.json').exists() and json.loads((job/'风格.json').read_text('utf8'))['music']==-1:b.fill(0)
 save(job/'配乐.wav',b)
 mix=job/'口播配乐.wav'
 sp.run([ff,'-v','error','-n','-i',job/'人声.wav','-i',job/'配乐.wav','-filter_complex','amix=inputs=2:normalize=0','-c:a','pcm_f32le',mix],check=True,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
 (job/'声音设置.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf8')
 return mix
def decode(src,filters='anull'):
 return np.frombuffer(sp.check_output([ff,'-v','error','-i',str(src),'-af',filters,'-ar','48000','-ac','2','-f','f32le','-'],creationflags=getattr(sp,'CREATE_NO_WINDOW',0)),'<f4').reshape(-1,2)
def steady(x):
 # Measure music alone every 100 ms, smooth correction over three seconds.
 h=rate//10
 p=np.mean(x[:len(x)//h*h].reshape(-1,h*2)**2,axis=1)
 if not len(p):return x
 def smooth(v,n):return np.convolve(np.pad(v,n,'edge'),np.ones(2*n+1)/(2*n+1),'valid')
 db=10*np.log10(smooth(p,8)+1e-10)
 gain=smooth(np.clip(cfg['配乐RMS']-db,-18,5),7)
 return x*np.interp(np.arange(len(x)),(np.arange(len(p))+.5)*h,10**(gain/20))[:,None]
def save(path,x):
 sp.run([ff,'-v','error','-y','-f','f32le','-ar','48000','-ac','2','-i','-','-af','alimiter=limit=0.86:level=false:latency=1',str(path)],input=x.astype('<f4').tobytes(),check=True,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))

