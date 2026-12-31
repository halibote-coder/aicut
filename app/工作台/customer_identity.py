"""Offline customer routing. Only completed jobs are evidence for future jobs."""
import hashlib, json, os, re, shutil, subprocess, tempfile, unicodedata
from pathlib import Path

def read(p):
    try:
        obj=json.loads(p.read_text('utf-8-sig'))
        return obj if isinstance(obj,dict) else {}
    except (OSError,ValueError):
        return {}

def write(p,value):
    temp=p.with_suffix('.pending')
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
    temp.replace(p)

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()

def record(job):
    return read(job/'客户识别.json')

def completed(root):
    for p in sorted(root.glob('*/客户识别.json')):
        item=read(p)
        state=read(p.parent/'state.json')
        if (state.get('pct')==100 and item.get('trusted') is True
            and item.get('profile')==state.get('profile') and item.get('name')
            and not (p.parent/'隔离记忆').exists()):
            yield p.parent,item

def norm(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).lower()

# Windows built-in OCR. No frame or recognized text leaves the local process.
OCR=r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] > $null
[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime] > $null
[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime] > $null
$m=[System.WindowsRuntimeSystemExtensions].GetMethods()|Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetGenericArguments().Count -eq 1}|Select-Object -First 1
function AwaitResult($op,$type) {
 $task=$m.MakeGenericMethod($type).Invoke($null,@($op))
 $task.GetAwaiter().GetResult()
}
$engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
foreach($p in [IO.Directory]::GetFiles($env:YZ_OCR,'*.jpg')){
 $file=AwaitResult ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p)) ([Windows.Storage.StorageFile])
 $stream=AwaitResult ($file.OpenReadAsync()) ([Windows.Storage.Streams.IRandomAccessStreamWithContentType])
 $decoder=AwaitResult ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
 $bitmap=AwaitResult ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 $result=AwaitResult ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
 foreach($line in $result.Lines){[Console]::WriteLine($line.Text)}
 $bitmap.Dispose()
 $stream.Dispose()
}
"""

def visual_text(ff,main,seg,cover):
    if os.name!='nt':return ''
    try:
        with tempfile.TemporaryDirectory() as tmp:
            opt=dict(creationflags=subprocess.CREATE_NO_WINDOW,stderr=subprocess.DEVNULL)
            for i,t in enumerate((seg[0][0],seg[len(seg)//2][0])):
                subprocess.run([ff,'-nostdin','-v','error','-ss',str(t),'-i',main,'-frames:v','1',
                                '-vf','scale=920:920:force_original_aspect_ratio=decrease',Path(tmp)/f'{i}.jpg'],
                               timeout=6,**opt)
            if cover.is_file():shutil.copyfile(cover,Path(tmp)/'cover.jpg')
            r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',OCR],
                             env={**os.environ,'YZ_OCR':tmp},stdout=subprocess.PIPE,timeout=12,**opt)
            return r.stdout.decode('utf-8-sig','replace') if not r.returncode else ''
    except (OSError,subprocess.SubprocessError):
        return ''

def clean(name):
    return (2<=len(name)<=28 and not re.search('今天|我们|大家|一家|一个|专业|做的|自己|来自|公司是|工厂里|客户|朋友|团队|这个|那个|品牌方|一直|非常|中国人',name)
            and name not in ('公司','品牌','厂家','工厂','企业','产品','设计师','老板','源头厂家','源头工厂','生产厂家','针织','面料','口播','视频','今天','行业','专业厂家'))

def identify(folder,title,lines,visual,assets,main_hash,records):
    text='，'.join(norm(s) for s in lines)
    paths={norm(p) for p in folder.parts[-4:]}
    title=norm(title)
    screen={norm(x) for x in visual.splitlines()}
    known={r['name'] for _,r in records}
    owners={}
    for _,r in records:
        for h in r.get('assets',[]):owners.setdefault(h,set()).add(r['name'])
    hits={}
    for h in set(assets):
        keys=owners.get(h,set())
        if len(keys)==1:
            k=next(iter(keys));hits[k]=hits.get(k,0)+1
    media={n for n,count in hits.items() if count>=2}
    same={r['name'] for _,r in records if r.get('main')==main_hash}
    # A quoted customer, partner or product mention is not a speaker identity.
    intro=r'(?:^|[，。！？,！!]|大家好|朋友们好|各位好)(?:这里是|我们是|欢迎来到|我是来自|我来自|我们(?:在)?|我是)'
    declarations=set()
    for m in re.finditer(intro+r'([a-z0-9一-龥]{2,28}?)(?=继续|一直|专注|致力|成立|深耕|主要|今天|已经|是一家|为您|为大家|的|[，。！？,！!]|$)',text):
        if clean(m[1]):declarations.add(m[1])
    # Plain "我们…" often begins an ordinary sentence. Require an actual name match.
    declarations={n for n in declarations if n in known|paths|screen or n in title
                  or re.search(r'(?:这里是|我们是|欢迎来到|我是来自|我来自|我是)'+re.escape(n),text)}
    for n in known|paths|screen:
        if clean(n) and re.search(intro+re.escape(n)+r'(?=继续|一直|专注|致力|成立|深耕|主要|今天|已经|是一家|为您|为大家|的|[，。！？,！!]|$)',text):
            declarations.add(n)
    path_names=known.intersection(paths)
    visible={n for n in known if n in screen}
    named={n for n in known if n in title}
    legal={x for x in screen|paths if re.fullmatch('[a-z0-9一-龥]{2,24}(?:有限公司|集团公司)',x)}
    corroborated={n for n in declarations if n in paths or n in screen or n in title or n in media
                  or n.endswith(('有限公司','集团公司'))}
    corroborated.update(n for n in legal if n in screen and n in paths)
    corroborated.update(n for n in visible if n in path_names or n in media)
    corroborated.update(n for n in media & path_names if n in text or n in named)
    # A matching master is not independent evidence of a customer.
    conflicts=declarations|path_names|visible|named|media|same|legal
    if len(conflicts)>1:return '', '多处身份线索冲突'
    if len(corroborated)!=1:return '', '缺少相互印证的身份线索'
    name=next(iter(corroborated))
    evidence=[k for k,v in [('口播自述',declarations),('目录',paths),('画面文字',screen),
              ('专属素材',media),('相同主片',same)] if name in v]
    if name in title:evidence.append('标题')
    return name,'、'.join(evidence)

def route(job,folder,title,main,others,seg,ff,old,main_hash):
    state=read(job/'state.json')
    entries=list(completed(job.parent))
    ordered=[digest(p) for p in others[:32]]
    assets=sorted(set(ordered))
    visual=visual_text(ff,main,seg,job/'参考封面.jpg')
    name,reason=identify(folder,title,[s[2] for s in seg],visual,assets,main_hash,entries)
    blocked='冲突' in reason
    if old:
        prior=record(old)
        if blocked and not prior.get('blocked'):
            raise ValueError('客户线索冲突，请新建独立作品，防止带入原版信息')
        blocked=blocked or prior.get('blocked',False) or (old/'隔离记忆').exists() or '冲突' in prior.get('reason','')
        if prior.get('main') and prior['main']!=main_hash:
            raise ValueError('主口播已更换，为避免带入上一版客户信息，请作为新作品制作')
        if not prior or (old/'隔离记忆').exists() or not prior.get('trusted'):
            name,reason='','旧版没有可靠客户归属，仅沿用当前项目'
        elif not name and prior.get('main')==main_hash and not blocked:
            name,reason=prior['name'],'同主片改稿，沿用已确认客户'
        elif name!=prior.get('name'):
            raise ValueError('客户线索与上一版冲突，请作为新作品制作，避免混入旧客户内容')
    key='client-'+hashlib.sha256(name.encode()).hexdigest() if name else 'isolated-'+job.name
    item=dict(name=name,trusted=bool(name),profile=key,reason=reason,assets=assets,orderedAssets=ordered,main=main_hash,blocked=blocked)
    write(job/'客户识别.json',item)
    state['profile']=key
    if name and not old and state.get('mode')=='auto':
        for p,r in reversed(entries):
            if r['profile']==key and read(p/'state.json').get('rememberCover') and (p/'参考封面.jpg').is_file():
                shutil.copyfile(p/'参考封面.jpg',job/'参考封面.jpg')
                state['mode']='reference'
                break
    write(job/'state.json',state)
    return item
