"""Validated audit-only configuration; no deletion switch."""
import json,os
from dataclasses import dataclass
from pathlib import Path
@dataclass(frozen=True)
class Config:
 storage_roots: tuple[Path,...]
 protected_roots: tuple[Path,...]
 agent_home: Path
 registry_dir: Path
 missing_days: int
 max_gap_hours: int

def path(value):
 if not isinstance(value,str) or not value.startswith('/') or value.startswith('//') or os.path.normpath(value)!=value: raise ValueError('absolute normalized path required')
 p=Path(value)
 if any(x.is_symlink() for x in (p,*p.parents)): raise ValueError('symlink path rejected')
 return p

def unique_keys(pairs):
 result={}
 for key,value in pairs:
  if key in result: raise ValueError('duplicate configuration key')
  result[key]=value
 return result

def load(filename):
 with open(filename,encoding='utf-8') as f: raw=json.load(f,object_pairs_hook=unique_keys)
 allowed={'storage_roots','protected_roots','agent_home','registry_dir','missing_days','max_gap_hours','mode'}
 if not isinstance(raw,dict) or set(raw)-allowed or raw.get('mode','audit')!='audit': raise ValueError('unsupported configuration or mode')
 def roots(key):
  values=raw[key]
  if not isinstance(values,list) or not values: raise ValueError('nonempty root list required')
  return tuple(path(x) for x in values)
 storage=roots('storage_roots'); protected=roots('protected_roots'); home=path(raw['agent_home']); registry=path(raw['registry_dir'])
 if any(p==Path('/') for p in (*storage,home,registry)): raise ValueError('unsafe root')
 days=raw.get('missing_days',7); gap=raw.get('max_gap_hours',36)
 if type(days) is not int or days<7 or type(gap) is not int or not 1<=gap<=36: raise ValueError('unsafe observation window')
 return Config(storage,tuple(dict.fromkeys((*protected,home,registry,Path('/tmp'),Path('/data')))),home,registry,days,gap)


def runtime_config():
 return load(os.environ["PROJECT_HISTORY_GC_CONFIG"])


def protected_target(value,cfg):
 try: p=path(value)
 except (ValueError,OSError): return True
 if p==Path('/') or p==Path('/mnt'): return True
 return any(p==r or r in p.parents or p in r.parents for r in cfg.protected_roots) or any(p==r or p in r.parents for r in cfg.storage_roots)
