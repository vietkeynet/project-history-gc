"""Conservative same-user process detection; no command arguments logged."""
import os,re
from pathlib import Path
PAT=re.compile(r'(^|[^a-z0-9])(claude|codex|opencode|omp)([^a-z0-9]|$)',re.I)
def scan():
 found=[]; unknown=0
 for p in Path('/proc').iterdir():
  if not p.name.isdecimal() or int(p.name)==os.getpid(): continue
  try:
   if p.stat().st_uid!=os.getuid(): continue
   comm=(p/'comm').read_text().strip()
   args=(p/'cmdline').read_bytes().split(b'\0')
   # Match executable names and script paths, not arbitrary prompt arguments.
   names=[comm]+[Path(os.fsdecode(x)).name for x in args[:2] if x]
   if any(PAT.search(n) for n in names): found.append(int(p.name))
  except (FileNotFoundError,ProcessLookupError): continue
  except OSError: unknown+=1
 return {'agent_candidates':len(found),'unreadable':unknown,'blocked':bool(found or unknown)}
if __name__=='__main__':
 assert PAT.search('codex-app-server') and PAT.search('omp') and PAT.search('opencode') and not PAT.search('compiler')
 print(scan())
