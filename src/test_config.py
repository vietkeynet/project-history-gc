import json,tempfile
from pathlib import Path
from config import load
with tempfile.TemporaryDirectory() as d:
 p=Path(d); f=p/'config.json'; base={'storage_roots':[str(p/'storage')],'protected_roots':['/data'],'agent_home':str(p/'home'),'registry_dir':str(p/'registry')}
 def check(changes,valid):
  f.write_text(json.dumps(base|changes))
  try: c=load(f)
  except ValueError: assert not valid
  else: assert valid and c.missing_days>=7
 check({},True)
 for x in ({'mode':'apply'},{'missing_days':6},{'max_gap_hours':37},{'storage_roots':['/']},{'agent_home':'relative'},{'registry_dir':'/a/../b'},{'unknown':1}): check(x,False)
 (p/'link').symlink_to(p/'home');check({'agent_home':str(p/'link')},False)
print('CONFIG_VALIDATION_PASS')
from config import protected_target
with tempfile.TemporaryDirectory() as d:
 p=Path(d); f=p/'config.json'; f.write_text(json.dumps({'storage_roots':[str(p/'storage')],'protected_roots':['/data'],'agent_home':str(p/'home'),'registry_dir':str(p/'registry')})); c=load(f)
 assert protected_target('/data/old',c)
 assert protected_target(str(p/'storage'),c)
 assert protected_target(str(p/'home'/'credentials'),c)
 assert protected_target('/mnt',c)
 assert not protected_target('/mnt/project-storage/old-project',c)
print('PROTECTED_TARGET_PASS')
