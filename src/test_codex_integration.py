"""Synthetic integration only; no production paths accepted."""
import tempfile, sqlite3, subprocess, sys, signal
from pathlib import Path
from transaction_journal import Journal
with tempfile.TemporaryDirectory(prefix='gc-codex-test-') as d:
 p=Path(d); j=Journal(p/'journal.db'); j.prepare('test','codex','/synthetic/gone',['history','logs','state']); j.close()
 for n in ('history','logs','state'):
  with sqlite3.connect(p/(n+'.db')) as c:
   c.execute('create table records(thread_id text primary key)'); c.executemany('insert into records values(?)',[('gone',),('keep',)])
 child='''import sys,sqlite3,os,signal
from pathlib import Path
from transaction_journal import Journal
p=Path(sys.argv[1]); j=Journal(p/'journal.db'); j.start('test',0)
with sqlite3.connect(p/'history.db') as c: c.execute('delete from records where thread_id=?',('gone',))
os.kill(os.getpid(),signal.SIGKILL)'''
 r=subprocess.run([sys.executable,'-c',child,d],cwd=Path(__file__).parent,timeout=10); assert r.returncode==-signal.SIGKILL
 j=Journal(p/'journal.db')
 while (step:=j.next_step('test')) is not None:
  seq,name,status=step
  with sqlite3.connect(p/(name+'.db')) as c:
   if status=='pending':
    j.start('test',seq); c.execute('delete from records where thread_id=?',('gone',)); c.commit()
   assert c.execute('select thread_id from records').fetchall()==[('keep',)]
   assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
   j.verified('test',seq,True)
 assert j.db.execute('select state from operations').fetchone()[0]=='done'
 j.close()
 print('CODEX_MULTI_DB_SYNTHETIC_RECOVERY_PASS')
