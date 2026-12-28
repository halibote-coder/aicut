from learn import *
from fontTools.ttLib import TTFont
def inventory():
 names={'咏宏体':None,'粗体':'Microsoft YaHei','细体':'Microsoft YaHei Light','江湖体':None,'知新体':None}
 options=[]
 for root in (Path('C:/Windows/Fonts'),Path(os.environ['LOCALAPPDATA'])/'Microsoft/Windows/Fonts',Path('字体库')):
  for p in root.glob('*'):
   if p.suffix.lower() not in ['.ttf','.otf','.ttc']:continue
   try:
    with TTFont(p,fontNumber=0,lazy=True) as f:
     vals=[n.toUnicode() for n in f['name'].names if n.nameID in (1,4,16)]
     family=f['name'].getDebugName(1)
     for k in names:
      if k in ''.join(vals)+p.stem and (k not in ('粗体','细体') or root==Path('字体库')):names[k]=family
     if 'YaHei' in str(vals) or root!=Path('C:/Windows/Fonts'):options.append([p.name,family])
   except Exception:continue
 dump('字体库/检测.json',dict(names=names,found=options))
 return names
if __name__=='__main__':print(inventory())
