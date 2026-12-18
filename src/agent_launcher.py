"""Opt-in launcher; existing agent binaries and PATH remain unchanged."""
import os,sys,subprocess
from pathlib import Path
from lifecycle_lock import lock
from config import runtime_config
def main():
 cfg=runtime_config()
 H=cfg.agent_home
 AGENTS={'claude':H/'.local/bin/claude','codex':H/'.local/bin/codex','opencode':H/'.opencode/bin/opencode','omp':H/'.bun/bin/omp'}
 if len(sys.argv)<2 or sys.argv[1] not in AGENTS: return 64
 path=AGENTS[sys.argv[1]]
 if not path.is_file(): return 127
 try:
  with lock(cfg.registry_dir/'agents.lock'):
   return subprocess.call([str(path),*sys.argv[2:]])
 except BlockingIOError:
  print('GC lock busy; retry later',file=sys.stderr);return 75
if __name__=='__main__': sys.exit(main())
