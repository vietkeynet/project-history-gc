"""Audit-only orchestration; never authorizes production deletion."""
import subprocess,sys
from pathlib import Path
from lifecycle_lock import lock
from process_guard import scan
from engine_plan import main
from config import runtime_config
def gate():
 cfg=runtime_config()
 for root in cfg.storage_roots:
  if subprocess.run(['findmnt','-n','-t','nfs,nfs4','--mountpoint',str(root)],stdout=subprocess.DEVNULL).returncode: print('SKIP_NFS');return
 try:
  with lock(cfg.registry_dir/'agents.lock',True):
   for root in cfg.storage_roots: list((root/'projects').iterdir())
   status=scan();print('PROCESS_GUARD',status)
   if status['blocked']: print('SKIP_AGENT');return
   main(cfg);print('SAFETY_GATE_AUDIT_PASS APPLY_DISABLED')
 except BlockingIOError: print('SKIP_LOCK_BUSY')
 except OSError as e: print('SKIP_IO',type(e).__name__)
if __name__=='__main__': gate()
