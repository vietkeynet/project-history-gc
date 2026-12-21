"""Isolated discovery integration; fake mount probe, real temporary SQLite."""
import json,os,sqlite3,subprocess,sys,tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
 p=Path(d); home=p/'home'; registry=p/'registry'; registry.mkdir(); (home/'.codex').mkdir(parents=True)
 roots=[p/'one',p/'two']
 for r in roots: (r/'projects').mkdir(parents=True)
 db=home/'.codex/state_5.sqlite'
 with sqlite3.connect(db) as c:
  c.execute('create table threads(cwd text,git_origin_url text)')
  c.execute('insert into threads values(?,?)',('/obsolete-example/project','https://example.org/team/project.git'))
 repo=roots[1]/'projects/project'; repo.mkdir(); subprocess.run(['git','init','-q',str(repo)],check=True); subprocess.run(['git','-C',str(repo),'remote','add','origin','https://example.org/team/project.git'],check=True)
 cfg=p/'config.json'; cfg.write_text(json.dumps({'storage_roots':list(map(str,roots)),'protected_roots':['/data'],'agent_home':str(home),'registry_dir':str(registry)}))
 bin=p/'bin'; bin.mkdir(); probe=bin/'findmnt'; probe.write_text('#!/bin/sh\ncase "$*" in *two*) exit 1;; esac\nexit 0\n'); probe.chmod(0o700)
 env=os.environ|{'PROJECT_HISTORY_GC_CONFIG':str(cfg),'PATH':str(bin)+':'+os.environ['PATH']}
 script=Path(__file__).with_name('gc.py')
 result=subprocess.run([sys.executable,str(script)],env=env,capture_output=True,text=True); assert result.returncode!=0 and 'NFS unavailable' in result.stderr and not (registry/'registry.sqlite').exists()
 print('MULTI_ROOT_MISSING_MOUNT_PASS')
 probe.write_text('#!/bin/sh\nexit 0\n')
 result=subprocess.run([sys.executable,str(script)],env=env,capture_output=True,text=True,check=True); assert 'GIT_RELOCATION_MATCH' in result.stdout,result.stdout
 with sqlite3.connect(registry/'registry.sqlite') as c:
  assert c.execute('select count(*) from observations').fetchone()[0]==0
  assert c.execute('select new_path from relocation_candidates').fetchone()[0]==str(repo)
 print('MULTI_ROOT_RELOCATION_PASS')
 from config import load
 from selective import purge_sessions
 c=sqlite3.connect(':memory:')
 try: purge_sessions(c,'/obsolete-example/project',apply=True,cfg=load(cfg))
 except RuntimeError: pass
 else: raise AssertionError('apply allowed')
 print('CONFIGURED_APPLY_DISABLED_PASS')
 # A timed-out repository probe makes the inventory incomplete: never record an orphan.
 registry2=p/'registry-timeout'; registry2.mkdir()
 settings=json.loads(cfg.read_text()); settings['registry_dir']=str(registry2); cfg.write_text(json.dumps(settings))
 slowgit=bin/'git'; slowgit.write_text('#!/bin/sh\nexec sleep 8\n'); slowgit.chmod(0o700)
 result=subprocess.run([sys.executable,str(script)],env=env,capture_output=True,text=True,timeout=10)
 assert result.returncode != 0 and 'SKIP: audit timeout' in result.stderr, (result.stdout,result.stderr)
 assert not (registry2/'registry.sqlite').exists()
 print('GIT_TIMEOUT_FAIL_CLOSED_PASS')
