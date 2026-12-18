"""Cooperative shared agent / exclusive GC lock; not a universal process lock."""
import fcntl,os,stat,tempfile,subprocess,sys
from contextlib import contextmanager
@contextmanager
def lock(path,exclusive=False):
 fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
 try:
  s=os.fstat(fd)
  if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1 or s.st_mode&0o077: raise RuntimeError('unsafe lock file')
  fcntl.flock(fd,(fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)|fcntl.LOCK_NB)
  yield
 finally: os.close(fd)
def test():
 with tempfile.TemporaryDirectory() as d:
  p=d+'/lock'
  code='from lifecycle_lock import lock; import sys;\nwith lock(sys.argv[1],sys.argv[2]=="ex"): pass'
  def run(mode): return subprocess.run([sys.executable,'-c',code,p,mode],cwd=os.path.dirname(__file__),capture_output=True).returncode
  with lock(p):
   assert run('sh')==0; assert run('ex')!=0
  with lock(p,True): assert run('sh')!=0 and run('ex')!=0
  assert run('ex')==0
 print('LIFECYCLE_COOPERATIVE_LOCK_PASS')
if __name__=='__main__': test()
