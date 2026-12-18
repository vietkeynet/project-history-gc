"""Read-only OMP project history planner."""
import sqlite3,tempfile
from pathlib import Path
from contextlib import closing

def plan(root,cwd):
 root=Path(root)
 with closing(sqlite3.connect((root/'agent.db').as_uri()+'?mode=ro',uri=True)) as a, closing(sqlite3.connect((root/'history.db').as_uri()+'?mode=ro',uri=True)) as h:
  ids={x[0] for x in a.execute('select id from threads where cwd=?',(cwd,))}
  hist={x[0] for x in h.execute('select distinct session_id from history where cwd=? union select distinct session_id from session_recaps where cwd=?',(cwd,cwd)) if x[0]}
  allids=ids|hist
  cross=any(h.execute('select 1 from history where session_id=? and (cwd is null or cwd<>?) union select 1 from session_recaps where session_id=? and (cwd is null or cwd<>?) limit 1',(i,cwd,i,cwd)).fetchone() or a.execute('select 1 from threads where id=? and (cwd is null or cwd<>?)',(i,cwd)).fetchone() for i in allids)
  memory=sum(a.execute('select count(*) from stage1_outputs where thread_id=?',(i,)).fetchone()[0] for i in allids)
  jobs=a.execute("select count(*) from jobs where status is null or lower(status) not in ('done','completed','failed','cancelled','canceled','succeeded')").fetchone()[0]
  counts={t:sum(h.execute('select count(*) from '+t+' where session_id=?',(i,)).fetchone()[0] for i in allids) for t in ('history','session_titles','session_recaps','composer_prediction_offers')}
  return {'threads':len(ids),'history_sessions':len(hist),'unmapped_sessions':len(hist-ids),'cross_project':cross,'memory':memory,'nonterminal_jobs':jobs,'counts':counts,'blocked':bool(cross or memory or jobs or hist-ids),'apply':False}

def selftest():
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)
  with closing(sqlite3.connect(p/'agent.db')) as c:
   c.executescript("create table threads(id text,cwd text);create table stage1_outputs(thread_id text);create table jobs(status text);insert into threads values('a','/gone'),('b','/keep');");c.commit()
  with closing(sqlite3.connect(p/'history.db')) as c:
   c.executescript("create table history(session_id text,cwd text);create table session_recaps(session_id text,cwd text);create table session_titles(session_id text);create table composer_prediction_offers(session_id text);insert into history values('a','/gone'),('b','/keep');");c.commit()
  assert plan(p,'/gone')['counts']['history']==1 and not plan(p,'/gone')['blocked']
  with closing(sqlite3.connect(p/'agent.db')) as c: c.execute("insert into stage1_outputs values('a')");c.commit()
  assert plan(p,'/gone')['blocked'] and not plan(p,'/keep')['blocked']
  with closing(sqlite3.connect(p/'history.db')) as c: c.execute("insert into history values('b','/gone')");c.commit()
  assert plan(p,'/keep')['cross_project']
 print('OMP_SYNTHETIC_PLAN_PASS')
if __name__=='__main__': selftest()
