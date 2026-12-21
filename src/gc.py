import os, pathlib, sqlite3, time, subprocess, json
from config import runtime_config, protected_target
# Leave headroom for the service's 60-second external timeout. Filesystem
# calls can still block in the kernel; never treat an incomplete scan as proof.
deadline=time.monotonic()+45
def budget(limit=45):
 remaining=deadline-time.monotonic()
 if remaining<=0: raise SystemExit('SKIP: audit timeout')
 return min(limit,remaining)

cfg=runtime_config(); H=cfg.agent_home; now=int(time.time()); shared=[]
for root in cfg.storage_roots:
 try:
  if subprocess.run(['findmnt','-n','-t','nfs,nfs4','--mountpoint',str(root)],stdout=subprocess.DEVNULL,timeout=budget(5)).returncode: raise SystemExit('SKIP: NFS unavailable')
 except subprocess.TimeoutExpired: raise SystemExit('SKIP: audit timeout')
 try:
  for base in (root,root/'projects'):
   for entry in base.iterdir():
    budget(); shared.append(entry)
 except OSError: raise SystemExit('SKIP: NFS inaccessible')
import re, urllib.parse

def identity(url):
 if not url: return None
 url=url.strip()
 if '://' in url:
  u=urllib.parse.urlsplit(url); host=u.hostname; path=u.path
 else:
  m=re.fullmatch(r'(?:[^@/]+@)?([^:/]+):(.+)',url)
  if not m: return None
  host,path=m.groups()
 if not host: return None
 return host.lower()+'/'+path.strip('/').removesuffix('.git').lower()

def git_id(p):
 try:
  v=subprocess.run(['git','-c','safe.directory='+str(p),'-C',str(p),'config','--local','--get','remote.origin.url'],capture_output=True,text=True,timeout=budget(3))
  return identity(v.stdout) if v.returncode==0 else None
 except subprocess.TimeoutExpired: raise SystemExit('SKIP: audit timeout')
 except (OSError,ValueError): return None
index={}
unresolved=[]
for p in shared:
 budget()
 try:
  if (p/'.git').exists():
   key=git_id(p)
   if key: index.setdefault(key,[]).append(str(p))
   else: unresolved.append(str(p))
 except OSError: continue
print('GIT_IDENTITIES_INDEXED',len(index),'REPOSITORIES',sum(map(len,index.values())),'UNRESOLVED',len(unresolved))
try: active=subprocess.check_output(["ps","-u",str(os.getuid()),"-o","comm="],text=True,timeout=budget(5)).lower().splitlines()
except subprocess.TimeoutExpired: raise SystemExit("SKIP: audit timeout")
budget()
print("ACTIVE_AGENTS", [x for x in active if any(a in x for a in ("claude","codex","opencode","omp"))])
r=sqlite3.connect(cfg.registry_dir/'registry.sqlite'); r.execute('create table if not exists observations(agent text,path text,first_missing integer,last_seen integer,primary key(agent,path))')
r.execute("create table if not exists repository_locations(identity text,path text,first_seen integer,last_seen integer,primary key(identity,path))")
r.execute("create table if not exists relocation_candidates(agent text,old_path text,new_path text,identity text,last_seen integer,primary key(agent,old_path,new_path))")
for key,locations in index.items():
 for location in locations:
  budget()
  r.execute("insert into repository_locations values(?,?,?,?) on conflict(identity,path) do update set last_seen=excluded.last_seen",(key,location,now,now))
queries=[('opencode','.local/share/opencode/opencode.db','select worktree from project union select directory from session union select directory from session_v2'),('codex','.codex/state_5.sqlite','select distinct cwd from threads'),('omp','.omp/agent/agent.db','select distinct cwd from threads')]
def claude_paths():
 for d in (H/'.claude/projects').glob('*'):
  budget()
  for f in d.glob('*.jsonl'):
   budget()
   try:
    with f.open() as stream:
     for line in stream:
      budget()
      row=json.loads(line)
      if isinstance(row.get('cwd'),str): yield row['cwd']; break
   except (OSError,ValueError): continue
queries.append(('claude',None,None))
for agent,rel,q in queries:
 budget()
 if rel is None: paths=set(claude_paths())
 else:
  p=H/rel
  if not p.exists(): continue
  try:
   with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2) as c: paths=[x[0] for x in c.execute(q)]
  except sqlite3.Error: print(agent,'SKIP database'); continue
 origins={}
 if agent=='codex':
  try:
   with sqlite3.connect((H/rel).as_uri()+'?mode=ro',uri=True,timeout=2) as c:
    for cwd,url in c.execute('select cwd,git_origin_url from threads where git_origin_url is not null'):
     budget()
     try:
      key=identity(url)
      if key: origins.setdefault(cwd,set()).add(key)
     except ValueError: continue
  except sqlite3.Error: pass
 for s in paths:
  budget()
  if not s or not s.startswith('/'): continue
  p=pathlib.Path(s)
  if protected_target(s,cfg): status='PROTECTED_OR_MIGRATION_UNKNOWN'
  else:
   try: p.stat(); status='EXISTS'
   except FileNotFoundError: status='POSSIBLE_RELOCATION' if any(x.name.casefold()==p.name.casefold() for x in shared) else 'MISSING_UNVERIFIED'
   except OSError: status='UNKNOWN'
  if status in ('MISSING_UNVERIFIED','POSSIBLE_RELOCATION') and any(k in index for k in origins.get(s,set())): status='GIT_RELOCATION_MATCH'
  r.execute('delete from relocation_candidates where agent=? and old_path=?',(agent,s))
  if status=='GIT_RELOCATION_MATCH':
   for key in origins.get(s,set()):
    for location in index.get(key,[]):
     r.execute('insert or replace into relocation_candidates values(?,?,?,?,?)',(agent,s,location,key,now))
  elif status in ('POSSIBLE_RELOCATION','PROTECTED_OR_MIGRATION_UNKNOWN') and p not in (H,pathlib.Path('/'),pathlib.Path('/tmp'),*cfg.storage_roots):
   for location in shared:
    if location.name.casefold()==p.name.casefold() and str(location)!=s:
     r.execute('insert or replace into relocation_candidates values(?,?,?,?,?)',(agent,s,str(location),None,now))
  if status=='MISSING_UNVERIFIED':
   r.execute('insert into observations values(?,?,?,?) on conflict(agent,path) do update set first_missing=case when excluded.last_seen-observations.last_seen>? then excluded.first_missing else observations.first_missing end,last_seen=excluded.last_seen',(agent,s,now,now,cfg.max_gap_hours*3600)); first=r.execute('select first_missing from observations where agent=? and path=?',(agent,s)).fetchone()[0]; status='REVIEW_REQUIRED' if now-first>=cfg.missing_days*86400 else status
  else: r.execute('delete from observations where agent=? and path=?',(agent,s))
  print(json.dumps({'agent':agent,'path':s,'status':status},ensure_ascii=False))
budget()
r.commit(); r.close()
print('AUDIT_ONLY: no history deleted')
