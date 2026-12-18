"""Metadata-only operation journal. Not connected to live deletion."""
import sqlite3, time, tempfile
from pathlib import Path

class Journal:
 def __init__(self,path):
  self.db=sqlite3.connect(path,timeout=5)
  self.db.execute('pragma journal_mode=DELETE')
  self.db.execute('pragma synchronous=FULL')
  self.db.execute('create table if not exists operations(id text primary key, agent text not null, target text not null, state text not null, updated integer not null)')
  self.db.execute('create table if not exists steps(operation_id text, seq integer, name text, state text, primary key(operation_id,seq))')
  self.db.commit()
 def prepare(self,oid,agent,target,steps):
  with self.db:
   self.db.execute('insert into operations values(?,?,?,?,?)',(oid,agent,target,'prepared',int(time.time())))
   self.db.executemany('insert into steps values(?,?,?,?)',[(oid,i,n,'pending') for i,n in enumerate(steps)])
 def next_step(self,oid):
  return self.db.execute("select seq,name,state from steps where operation_id=? and state!='done' order by seq limit 1",(oid,)).fetchone()
 def start(self,oid,seq):
  with self.db:
   row=self.next_step(oid)
   if not row or row[0]!=seq or row[2]!='pending': raise RuntimeError('reconcile required or invalid order')
   self.db.execute("update steps set state='running' where operation_id=? and seq=?",(oid,seq))
   self.db.execute("update operations set state='running',updated=? where id=?",(int(time.time()),oid))
 def verified(self,oid,seq,postcondition):
  if postcondition is not True: raise RuntimeError('postcondition not verified')
  with self.db:
   row=self.next_step(oid)
   if not row or row[0]!=seq or row[2]!='running': raise RuntimeError('invalid step')
   self.db.execute("update steps set state='done' where operation_id=? and seq=?",(oid,seq))
   if self.next_step(oid) is None: self.db.execute("update operations set state='done',updated=? where id=?",(int(time.time()),oid))
 def close(self): self.db.close()

def selftest():
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'journal.sqlite'; j=Journal(p); j.prepare('test','codex','/synthetic/gone',['history','state']); j.start('test',0); j.close()
  j=Journal(p); assert j.next_step('test')==(0,'history','running')
  try: j.start('test',0)
  except RuntimeError: pass
  else: raise AssertionError('blind replay')
  try: j.verified('test',0,False)
  except RuntimeError: pass
  else: raise AssertionError('unverified completion')
  j.verified('test',0,True); j.start('test',1); j.verified('test',1,True)
  assert j.next_step('test') is None
  assert j.db.execute('select state from operations').fetchone()[0]=='done'
  assert j.db.execute('pragma integrity_check').fetchone()[0]=='ok'; j.close()
 print('GC_JOURNAL_SYNTHETIC_PASS')
if __name__=='__main__': selftest()
