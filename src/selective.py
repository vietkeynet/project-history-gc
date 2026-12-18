"""Selective OpenCode history deletion core; not wired to production GC."""
import sqlite3
import os
import subprocess
import stat
from pathlib import Path

def purge_sessions(db, directory, *, apply=False, cfg=None):
 if cfg is not None:
  from config import protected_target
  if protected_target(directory,cfg): raise ValueError("configured protected directory")
  if apply: raise RuntimeError("configured mode is audit-only")
 if not directory.startswith('/') or os.path.normpath(directory)!=directory or directory in ('/','/tmp','/home/example','/data','/mnt','/mnt/project-storage') or directory.startswith(('/data/','/tmp/')):
  raise ValueError('protected directory')
 db.execute('pragma foreign_keys=on')
 db.execute('pragma secure_delete=on')
 db.execute('begin exclusive')
 try:
  counts={}
  for table in ('session','session_v2'):
   counts[table]=db.execute('select count(*) from '+table+' where directory=?',(directory,)).fetchone()[0]
   cols={x[1] for x in db.execute('pragma table_info('+table+')')}
   for link in ('parent_id','fork_session_id'):
    if link in cols and db.execute('select 1 from '+table+' where (directory is null or directory<>?) and '+link+' in (select id from '+table+' where directory=?) limit 1',(directory,directory)).fetchone(): raise RuntimeError('cross-project session link')
   for dependent in ('automation','artifact','job','blob_v2','part'):
    dcols={x[1] for x in db.execute('pragma table_info('+dependent+')')}
    if 'session_id' in dcols and db.execute('select 1 from '+dependent+' where session_id in (select id from '+table+' where directory=?) limit 1',(directory,)).fetchone(): raise RuntimeError('protected dependent: '+dependent)
  if apply:
   for table in ('session','session_v2'): db.execute('delete from '+table+' where directory=?',(directory,))
  if db.execute('pragma foreign_key_check').fetchone(): raise RuntimeError('foreign key violation')
  if apply: db.commit()
  else: db.rollback()
  return counts
 except BaseException:
  db.rollback(); raise

def preflight(directory):
 # Fail closed on missing mount, symlink ambiguity or active agent.
 if subprocess.run(['findmnt','-n','-t','nfs,nfs4','--mountpoint','/mnt/project-storage'],stdout=subprocess.DEVNULL).returncode: raise RuntimeError('NFS unavailable')
 os.stat('/mnt/project-storage/projects')
 p=Path(directory)
 for parent in (p,*p.parents):
  try:
   if stat.S_ISLNK(parent.lstat().st_mode): raise RuntimeError('symlink path')
  except FileNotFoundError: pass
 try: p.lstat()
 except FileNotFoundError: pass
 else: raise RuntimeError('project exists')
 active=subprocess.check_output(['ps','-u',str(os.getuid()),'-o','comm='],text=True).lower().splitlines()
 if any(any(a in x for a in ('opencode','claude','codex','omp')) for x in active): raise RuntimeError('agent active')

def selftest():
 c=sqlite3.connect(':memory:'); c.executescript('''pragma foreign_keys=on;
 create table credential(id integer primary key);
 insert into credential values(1);
 create table session(id integer primary key,directory text);
 create table session_v2(id integer primary key,directory text);
 create table message(id integer primary key,session_id integer references session(id) on delete cascade);
 create table session_message(id integer primary key,session_id integer references session_v2(id) on delete cascade);
 insert into session values(1,'/test/removed'),(2,'/test/keep'),(3,'/test/removed-child');
 insert into session_v2 select * from session;
 insert into message values(1,1),(2,2),(3,3);
 insert into session_message select * from message;''')
 assert purge_sessions(c,'/test/removed')=={'session':1,'session_v2':1}
 assert c.execute('select count(*) from session').fetchone()[0]==3
 purge_sessions(c,'/test/removed',apply=True)
 for t in ('session','session_v2','message','session_message'): assert c.execute('select count(*) from '+t).fetchone()[0]==2
 assert c.execute('select count(*) from credential').fetchone()[0]==1
 try: purge_sessions(c,'/data/old',apply=True)
 except ValueError: pass
 else: raise AssertionError('protected path')
 c.execute('create table automation(session_id integer)'); c.execute('insert into automation values(2)'); c.commit()
 try: purge_sessions(c,'/test/keep',apply=True)
 except RuntimeError: pass
 else: raise AssertionError('automation guard')
 assert c.execute('select count(*) from session').fetchone()[0]==2
 c.execute('delete from automation'); c.execute('alter table session add column parent_id integer'); c.execute('update session set parent_id=2 where id=3'); c.commit()
 try: purge_sessions(c,'/test/keep',apply=True)
 except RuntimeError: pass
 else: raise AssertionError('cross-project guard')
 assert c.execute('select count(*) from session').fetchone()[0]==2
 for path in ('/data','/tmp/a','/home/example/../dev'):
  try: purge_sessions(c,path,apply=True)
  except ValueError: pass
  else: raise AssertionError('path guard')
 assert c.execute('pragma integrity_check').fetchone()[0]=='ok' 
 print('SYNTHETIC_SELECTIVE_DELETE_PASS')
if __name__=='__main__': selftest()
