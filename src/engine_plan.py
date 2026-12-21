"""Read-only adapter dispatch. No deletion entry point."""
import json,sqlite3,time,os
from pathlib import Path
from contextlib import closing
from codex_plan import plan as codex
from omp_plan import plan as omp
from claude_plan import plan as claude
from config import runtime_config, protected_target
def dispatch(agent,path,cfg):
 H=cfg.agent_home
 if agent=='codex': return codex(H/'.codex',path)
 if agent=='omp': return omp(H/'.omp/agent',path)
 if agent=='claude': return claude(H/'.claude/projects',path)
 if agent=='opencode':
  p=H/'.local/share/opencode/opencode.db'
  with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2)) as c:
   return {'sessions':{t:c.execute('select count(*) from '+t+' where directory=?',(path,)).fetchone()[0] for t in ('session','session_v2')},'blocked':True,'apply':False,'reason':'selective adapter preflight not integrated'}
 raise ValueError('unknown agent')
def main(cfg=None):
 cfg=cfg or runtime_config()
 now=int(time.time()); count=0
 with closing(sqlite3.connect((cfg.registry_dir/'registry.sqlite').as_uri()+'?mode=ro',uri=True)) as c:
  rows=c.execute('select agent,path from observations where last_seen-first_missing>=? and last_seen>=?',(cfg.missing_days*86400,now-cfg.max_gap_hours*3600)).fetchall()
  for agent,path in rows:
   count+=1
   try:
    if protected_target(path,cfg): result={'blocked':True,'reason':'protected path'}
    else: result=dispatch(agent,path,cfg)
   except (OSError,ValueError,sqlite3.Error) as e: result={'blocked':True,'error_type':type(e).__name__}
   print(json.dumps({'agent':agent,'path':path,'plan':result,'apply':False}))
 print('ENGINE_READONLY_CANDIDATES',count)
if __name__=='__main__': main()
