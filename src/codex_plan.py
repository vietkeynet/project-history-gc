"""Read-only Codex deletion planner. No production mutation API."""
import sqlite3
from pathlib import Path
from contextlib import closing

def plan(root, cwd):
 root=Path(root)
 def connect(name): return sqlite3.connect((root/name).as_uri()+'?mode=ro',uri=True,timeout=2)
 with closing(connect('state_5.sqlite')) as c:
  rows=list(c.execute('select id,rollout_path from threads where cwd=?',(cwd,)))
  ids={x[0] for x in rows}
  other_rollouts={x[0] for x in c.execute('select rollout_path from threads where cwd is null or cwd<>?',(cwd,))}
  edges=c.execute('select parent_thread_id,child_thread_id from thread_spawn_edges')
  cross=any((a in ids)!=(b in ids) for a,b in edges)
 result={'threads':len(ids),'cross_project_edge':cross,'protected':{},'history':{},'apply':False}
 for name,tables in [('goals_1.sqlite',['thread_goals','thread_goal_continuation_deferrals']),('memories_1.sqlite',['stage1_outputs']),('queue_1.sqlite',['queued_items','queued_thread_revisions']),('thread_history_1.sqlite',['thread_turns','thread_items','thread_history_projection_state','thread_realtime_items']),('logs_2.sqlite',['logs'])]:
  with closing(connect(name)) as c:
   for t in tables:
    count=sum(c.execute('select count(*) from '+t+' where thread_id=?',(i,)).fetchone()[0] for i in ids)
    result['protected' if name in ('goals_1.sqlite','memories_1.sqlite','queue_1.sqlite') else 'history'][t]=count
 rollouts={x[1] for x in rows if x[1]}
 unsafe=0
 for raw in rollouts:
  p=Path(raw)
  allowed=any(p.is_relative_to(root/n) for n in ('sessions','archived_sessions'))
  if not allowed or not p.is_absolute() or '..' in p.parts or any(x.is_symlink() for x in (p,*p.parents)) or p.suffix!='.jsonl' or raw in other_rollouts: unsafe+=1
 with closing(connect('turn_metadata_1.sqlite')) as c:
  result['history']['turn_metadata_exact_rollout']=sum(c.execute('select count(*) from turns where rollout=?',(x,)).fetchone()[0] for x in rollouts)
 result['rollouts']={'count':len(rollouts),'unsafe':unsafe,'missing_reference':sum(not x[1] for x in rows)}
 result['blocked']=cross or any(result['protected'].values()) or unsafe>0 or result['rollouts']['missing_reference']>0
 return result

def selftest():
 import tempfile
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)
  schemas={'state_5.sqlite':'create table threads(id text,cwd text,rollout_path text);create table thread_spawn_edges(parent_thread_id text,child_thread_id text);insert into threads values(\'a\',\'/gone\',null),(\'b\',\'/keep\',null);','goals_1.sqlite':'','memories_1.sqlite':'','queue_1.sqlite':'','thread_history_1.sqlite':'','logs_2.sqlite':'','turn_metadata_1.sqlite':'create table turns(rollout text,turn_id text);'}
  tables={'goals_1.sqlite':['thread_goals','thread_goal_continuation_deferrals'],'memories_1.sqlite':['stage1_outputs'],'queue_1.sqlite':['queued_items','queued_thread_revisions'],'thread_history_1.sqlite':['thread_turns','thread_items','thread_history_projection_state','thread_realtime_items'],'logs_2.sqlite':['logs']}
  for n,s in schemas.items():
   with closing(sqlite3.connect(root/n)) as c:
    c.executescript(s+''.join('create table '+t+'(thread_id text);' for t in tables.get(n,[]))); c.commit()
  with closing(sqlite3.connect(root/'state_5.sqlite')) as c:
   for i in ('a','b'): c.execute('update threads set rollout_path=? where id=?',(str(root/'sessions'/(i+'.jsonl')),i))
   c.commit()
  assert plan(root,'/gone')['threads']==1 and not plan(root,'/gone')['blocked']
  with closing(sqlite3.connect(root/'memories_1.sqlite')) as c: c.execute("insert into stage1_outputs values('a')"); c.commit()
  assert plan(root,'/gone')['blocked'] and not plan(root,'/keep')['blocked']
  with closing(sqlite3.connect(root/'state_5.sqlite')) as c: c.execute("insert into thread_spawn_edges values('a','b')"); c.commit()
  assert plan(root,'/keep')['cross_project_edge']
 print('CODEX_SYNTHETIC_PLAN_PASS')
if __name__=='__main__': selftest()
