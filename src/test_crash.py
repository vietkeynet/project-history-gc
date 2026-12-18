import tempfile, subprocess, sys, sqlite3, signal
from pathlib import Path
from transaction_journal import Journal
with tempfile.TemporaryDirectory() as d:
 p=Path(d); j=Journal(p/'journal.db'); j.prepare('op','codex','/synthetic/gone',['history']); j.close()
 c=sqlite3.connect(p/'history.db'); c.execute('create table history(id integer primary key)'); c.executemany('insert into history values(?)',[(1,),(2,)]); c.commit(); c.close()
 child='''import sys,sqlite3,os,signal
from transaction_journal import Journal
from pathlib import Path
p=Path(sys.argv[1]); j=Journal(p/'journal.db'); j.start('op',0)
c=sqlite3.connect(p/'history.db'); c.execute('delete from history where id=1'); c.commit(); os.kill(os.getpid(),signal.SIGKILL)'''
 r=subprocess.run([sys.executable,'-c',child,d],cwd=Path(__file__).parent,timeout=10); assert r.returncode==-signal.SIGKILL
 j=Journal(p/'journal.db'); assert j.next_step('op')==(0,'history','running')
 c=sqlite3.connect(p/'history.db'); assert c.execute('select id from history').fetchall()==[(2,)]; j.verified('op',0,c.execute('select count(*) from history where id=1').fetchone()[0]==0); assert j.next_step('op') is None
 assert c.execute('pragma integrity_check').fetchone()[0]=='ok'; assert j.db.execute('pragma integrity_check').fetchone()[0]=='ok'; c.close(); j.close()
 print('SIGKILL_AFTER_COMMIT_RECONCILE_PASS')
with tempfile.TemporaryDirectory() as d:
 p=Path(d); j=Journal(p/'journal.db'); j.prepare('op','codex','/synthetic/gone',['history']); j.close()
 c=sqlite3.connect(p/'history.db'); c.execute('create table history(id integer primary key)'); c.execute('insert into history values(1)'); c.commit(); c.close()
 r=subprocess.run([sys.executable,'-c',child.replace('c.commit(); os.kill','os.kill'),d],cwd=Path(__file__).parent,timeout=10); assert r.returncode==-signal.SIGKILL
 j=Journal(p/'journal.db'); c=sqlite3.connect(p/'history.db'); assert c.execute('select id from history').fetchall()==[(1,)]; assert j.next_step('op')==(0,'history','running'); c.close(); j.close()
 print('SIGKILL_BEFORE_COMMIT_FAIL_CLOSED_PASS')
