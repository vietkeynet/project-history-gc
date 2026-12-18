"""Read-only Claude session inventory; never inspect memory directories."""
import json,os,tempfile
from pathlib import Path

def plan(root,cwd):
 root=Path(root); result={'eligible':0,'mixed':0,'unknown':0,'protected':0,'apply':False}
 for base,dirs,files in os.walk(root,followlinks=False):
  p=Path(base); dirs[:]=[n for n in dirs if n.lower()!='memory' and not (p/n).is_symlink()]
  for n in files:
   f=p/n
   if f.suffix!='.jsonl': continue
   if f.is_symlink() or not f.is_file() or f.stat().st_nlink!=1: result['protected']+=1;continue
   paths=set(); bad=False
   try:
    with f.open() as stream:
     for line in stream:
      if not line.strip(): continue
      obj=json.loads(line)
      if not isinstance(obj,dict): bad=True;break
      v=obj.get('cwd')
      if isinstance(v,str): paths.add(v)
   except (OSError,ValueError): bad=True
   if bad or not paths: result['unknown']+=1
   elif cwd in paths:
    result['eligible' if paths=={cwd} else 'mixed']+=1
 return result

def test():
 with tempfile.TemporaryDirectory() as d:
  p=Path(d); (p/'memory').mkdir(); (p/'memory'/'keep.jsonl').write_text('{"cwd":"/gone"}\n'); (p/'a.jsonl').write_text('{"cwd":"/gone"}\n'); (p/'b.jsonl').write_text('{"cwd":"/gone"}\n{"cwd":"/keep"}\n'); (p/'c.jsonl').write_text('bad'); (p/'link.jsonl').symlink_to(p/'a.jsonl'); r=plan(p,'/gone'); assert r=={'eligible':1,'mixed':1,'unknown':1,'protected':1,'apply':False},r
 print('CLAUDE_SYNTHETIC_PLAN_PASS')
if __name__=='__main__': test()
