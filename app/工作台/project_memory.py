"""Project memory is structural. Never expose a past transcript, brief or customer name."""
from customer_identity import read, write, record
import re,json

OPENINGS=('人物直述','问题引入','结论前置','细节先行','故事起笔')

def intent(old,brief):
    if re.search('忽略历史|恢复默认|不参考历史|重新随机',brief):return '独立制作'
    if re.search('保持原|沿用原|照原|不要重剪|不要重新|只改|仅改|只换|仅换|仅修改',brief):
        return '局部改稿' if old else '沿用结构'
    if old and not re.search('换个思路|重新创作|重新剪辑|完全重剪|全新剪法|换个剪法',brief):return '局部改稿'
    return '自由创作'

def eligible(r):
    return (isinstance(r.get('main'),str) and re.fullmatch('[0-9a-f]{64}',r['main'])
            and '冲突' not in r.get('reason','') and not r.get('blocked'))

def related(job):
    """Priority: identical master in the same trust scope, then verified customer."""
    cur=record(job)
    if not eligible(cur) or (job/'隔离记忆').exists():return []
    candidates=[]
    for f in job.parent.glob('*/客户识别.json'):
        p=f.parent
        if p==job or (p/'隔离记忆').exists():continue
        r=read(f); state=read(p/'state.json')
        if state.get('pct')!=100 or not eligible(r) or not r.get('profile') or state.get('profile')!=r['profile']:continue
        project=r['main']==cur['main']
        if r.get('trusted') is True:
            if not cur.get('trusted') or r['profile']!=cur['profile'] or r.get('name')!=cur.get('name'):continue
        elif not project or r.get('trusted') is not False or cur.get('trusted') or r.get('name'):continue
        candidates.append((project,state.get('queuedAt') or 0,p.name,state.get('family') or p.name,p,r))
    seen=set(); result=[]
    for same,_,_,family,p,r in sorted(candidates,reverse=True):
        if family in seen:continue
        seen.add(family);result.append((p,r,same))
        if len(result)==8:break
    return result

def features(rows,opening,windows,focus,camera,lookup):
    inserts=[]; sequence=[]
    for k,(a,z,_,b) in enumerate(rows):
        sequence.append(round(a,2))
        if type(b)!=int or b<=0:continue
        start,delay,span=windows.get(str(k),[0,0,min(z-a,3.5)])
        inserts.append([k,lookup.get(b,0),round(start,2),round(delay,2),round(span,2)])
    return dict(opening=opening if opening in OPENINGS else '未知',sentences=len(rows),
                first_insert=inserts[0][0] if inserts else None,inserts=len(inserts),highlights=len(focus),
                reuse=sorted({x[1] for x in inserts if x[1]}),sequence=sequence[:120],
                shots=inserts[:32],moves=[int(k) for k in camera if str(k).isdigit()][:20])

def recent_edits(job,stamp):
    history=[];now=record(job).get('orderedAssets',[])
    for directory,r,same in related(job):
        try:
            plan=read(directory/'执行.json')
            if not plan.get('cuts'):continue
            source=r.get('orderedAssets')
            if source is not None and now:
                lookup={i:now.index(h)+1 for i,h in enumerate(source,1) if h in now}
            else:
                prior=json.loads((directory/'素材清单.json').read_text('utf8'))
                lookup={i:stamp.index(x) for i,x in enumerate(prior[1:],1) if x in stamp[1:]}
            info=features(plan['cuts'],plan.get('opening'),plan.get('windows',{}),plan.get('focus',[]),plan.get('camera',{}),lookup)
            info['sameProject']=same
            if not same:
                for key in ('sequence','shots','moves'):info.pop(key)
            else:info['focusAt']=[i for i,row in enumerate(plan['cuts']) if any(w in row[2] for w in plan.get('focus',[]))][:18]
            history.append(info)
        except (ValueError,TypeError,KeyError,IndexError,OSError,AttributeError):continue
    return history

def instructions(history):
    if not any(h['sameProject'] for h in history):return ''
    return """
recent 按同项目优先、从新到旧排列。sameProject 为同一主片。sequence 是原片句子起秒，shots 每项为[成片句序从0起,当前素材编号或0表示已不在库,素材起秒,句内延迟,时长]，moves、focusAt 为推拉和重点位置。结合真实原话，比较开场、前五秒镜头组合、人物留白、论据顺序和重点分布。优先寻找能传达相同事实的不同表达，不能为求变化删掉信息、乱序或用无关插镜。只换音乐、改开场标签不算新剪法。
同主片请优先尝试一种不同的开场和一种不同的插镜布局。若存在同样自然且符合本次要求的方案，另给 variants 数组，最多两个。每项含 opening、order（主方案所有原句编号的完整排列）、shots（按原句编号字符串指定替换素材，可用0留人物）、windows（按原句编号字符串指定新窗口）、summary（说明新方案）。未变的镜头沿用；换素材不继承旧窗口。只有确保语义、因果、指代、时间顺序和用户指定内容不受损时才可提供。若无合适替代，variants 留空，在 summary 中说明保留原因。不要输出多套全文。
"""

def signature(d,seg):
    return [(round(seg[i][0],2),b,d.get('windows',{}).get(str(i))) for i,_,b in d['cuts']]

def cost(d,seg,h):
    seq=signature(d,seg)[:120]
    old=h['sequence']
    if not old or not seq:return 0
    # Compare source time and cue placement, not the model's opening label.
    match=sum(a==b for (a,_,_),b in zip(seq,old))/max(len(seq),len(old))
    shots={x[0]:x[1:] for x in h['shots']}
    current={i:(b,w) for i,(_,b,w) in enumerate(seq) if b}
    union=shots.keys()|current.keys()
    sim=0
    for i in shots.keys()&current.keys():
        b,w=current[i]
        if b==shots[i][0]:
            sim+=1 if not w or w==shots[i][1:] else .5
    return 4*(seq[0][0]==old[0])+2*match+3*(sim/len(union) if union else 1)+int(bool(seq[0][1])==(0 in shots))

def select(d,seg,history,points,lengths,requirements):
    same=[h for h in history if h['sameProject']]
    variants=d.get('variants')
    if not same or not isinstance(variants,list):return d
    rows=d['cuts']
    if not isinstance(rows,list) or any(not isinstance(row,list) or len(row)!=3 for row in rows):return d
    if not rows or any(type(i)!=int or not 0<=i<len(seg) or type(b)!=int for i,_,b in rows):return d
    index={i:(s,b) for i,s,b in rows}
    if len(index)!=len(rows) or not isinstance(d.get('windows',{}),dict):return d
    if re.search('指定|固定开场|必须|保持原|按原顺序|不要调整顺序|不要插镜|纯口播|不要产品镜头',requirements):return d
    moving={x[0] for x in (d.get('camera') or []) if isinstance(x,list) and len(x)==3 and type(x[0])==int} if isinstance(d.get('camera'),list) else set()
    options=[d]
    for v in variants[:2]:
        if not isinstance(v,dict) or v.get('opening') not in OPENINGS:continue
        order=v.get('order');shots=v.get('shots',{});change=v.get('windows',{})
        if not isinstance(order,list) or len(order)!=len(index) or any(type(i)!=int for i in order) or set(order)!=set(index):continue
        if not isinstance(shots,dict) or not isinstance(change,dict) or not (shots.keys()|change.keys())<={str(i) for i in order}:continue
        windows=dict(d.get('windows',{}));cuts=[];elapsed=0;end=-100
        for k,i in enumerate(order):
            s,b=index[i];key=str(i);new=shots.get(key,b);length=seg[i][1]-seg[i][0]
            if type(new)!=int or (new and new not in points) or (not new and key in change):break
            if new!=b or not new:windows.pop(key,None)
            if key in change:windows[key]=change[key]
            if new:
                if i in moving or (not k and v['opening']!='细节先行') or k==len(order)-1 or length<1.25:break
                w=windows.get(key,[points[new][0],0,min(3.5,length,lengths[new]-points[new][0])])
                if not isinstance(w,list) or len(w)!=3 or any(type(x) not in (int,float) for x in w):break
                start,delay,duration=w
                if start not in points[new] or not 1<=duration<=5 or not 0<=delay<=length-duration+.001 or start+duration>lengths[new]+.001:break
                if elapsed+delay-end<.8 or (not k and delay):break
                end=elapsed+delay+duration
            elif key in change or (not k and v['opening']=='细节先行'):break
            cuts.append([i,s,new]);elapsed+=length
        else:
            if not isinstance(v.get('summary'),str) or not v['summary'].strip():continue
            options.append(dict(d,cuts=cuts,windows=windows,opening=v['opening'],summary=v['summary'][:500],equivalents={}))
    def rank(opt):
        scores=[cost(opt,seg,h) for h in same]
        return max(scores),sum(scores),scores[0]
    return min(options,key=rank)

def audit(job,history,mode,changed,decision):
    plan=read(job/'执行.json');rows=plan['cuts']
    f=features(rows,plan.get('opening'),plan.get('windows',{}),plan.get('focus',[]),plan.get('camera',{}),{i:i for i in range(1,33)})
    same=[h for h in history if h['sameProject']]
    note=f"{mode} · 同主片参考 {len(same)} 条 · 其他同客户参考 {len(history)-len(same)} 条"
    if changed:note+=' · 已采用差异更大的备选方案'
    if same:
        last=same[0]
        diff=[name for k,name in [('sequence','选句或顺序'),('shots','插镜或时机'),('moves','镜头运动')] if f[k]!=last[k]]
        if f['sequence'][0]!=last['sequence'][0]:diff.insert(0,'开场原话')
        note+=' · 对比上次：'+('、'.join(diff)+'有变化' if diff else '开场、选句、插镜及运动相同')
    write(job/'剪法对比.json',dict(note=note,mode=mode,projectCount=len(same),usedVariant=changed,
                                      summary=str(decision.get('summary',''))[:500]))
    write(job/'采用方案.json',{k:v for k,v in decision.items() if k not in ('variants','equivalents')})

def locked_revision(decision,previous,seg,brief):
    # Narrow packaging edits cannot rewrite the timeline.
    if not re.search('只改|仅改|仅修改|只换|仅换|只调|只修改',brief):return decision
    if not re.search('封面|配乐|音乐|字体|字色|颜色|音效|字号|重点',brief):return decision
    if re.search('插镜|开场|片段|顺序|口误|改词|删掉|替换台词|剪掉|字幕内容|错字|推拉|放大|缩放',brief):return decision
    ids={(a,z):i for i,(a,z,_) in enumerate(seg)}
    rows=previous.get('cuts',[])
    if not rows or any((a,z) not in ids for a,z,_,_ in rows):return decision
    keep=[[ids[a,z],t,b] for a,z,t,b in rows]
    result=dict(decision,cuts=keep,windows={},camera=[],opening=previous.get('opening','人物直述'))
    if '重点' not in brief:result['focus']=previous.get('focus',[])
    return result
