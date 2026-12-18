"""Audit-only orchestration; never authorizes production deletion."""
import subprocess,sys
from pathlib import Path
from lifecycle_lock import lock
from process_guard import scan
from engine_plan import main
ROOT=Path('/mnt/project-storage')
def gate():
 if subprocess.run(['findmnt','-n','-t','nfs,nfs4','--mountpoint',str(ROOT)],stdout=subprocess.DEVNULL).returncode: print('SKIP_NFS');return
 try:
  with lock('/var/lib/project-history-gc/agents.lock',True):
   list((ROOT/'projects').iterdir())
   status=scan();print('PROCESS_GUARD',status)
   if status['blocked']: print('SKIP_AGENT');return
   main();print('SAFETY_GATE_AUDIT_PASS APPLY_DISABLED')
 except BlockingIOError: print('SKIP_LOCK_BUSY')
 except OSError as e: print('SKIP_IO',type(e).__name__)
if __name__=='__main__': gate()
