"""Read-only adapter dispatch. No deletion entry point."""
import json,sqlite3,time,os
from pathlib import Path
from contextlib import closing
from codex_plan import plan as codex
from omp_plan import plan as omp
from claude_plan import plan as claude
H=Path.home()
def dispatch(agent,path):
 if agent=='codex': return codex(H/'.codex',path)
 if agent=='omp': return omp(H/'.omp/agent',path)
 if agent=='claude': return claude(H/'.claude/projects',path)
 if agent=='opencode':
  p=H/'.local/share/opencode/opencode.db'
  with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2)) as c:
   return {'sessions':{t:c.execute('select count(*) from '+t+' where directory=?',(path,)).fetchone()[0] for t in ('session','session_v2')},'blocked':True,'apply':False,'reason':'selective adapter preflight not integrated'}
 raise ValueError('unknown agent')
def main():
 now=int(time.time()); count=0
 with closing(sqlite3.connect('file:/var/lib/project-history-gc/registry.sqlite?mode=ro',uri=True)) as c:
  rows=c.execute('select agent,path from observations where last_seen-first_missing>=604800 and last_seen>=?',(now-129600,)).fetchall()
  for agent,path in rows:
   count+=1
   try: result=dispatch(agent,path)
   except (OSError,ValueError,sqlite3.Error) as e: result={'blocked':True,'error_type':type(e).__name__}
   print(json.dumps({'agent':agent,'path':path,'plan':result,'apply':False}))
 print('ENGINE_READONLY_CANDIDATES',count)
if __name__=='__main__': main()
