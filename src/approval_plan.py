"""Project-scoped, review-only approval receipts. No mutation or apply entry point."""
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import time
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from config import protected_target, runtime_config, unique_keys

VERSION = 1
TTL_SECONDS = 3600


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def config_id(cfg):
    return digest({"storage": list(map(str, cfg.storage_roots)),
                   "protected": sorted(map(str, cfg.protected_roots)),
                   "home": str(cfg.agent_home), "registry": str(cfg.registry_dir),
                   "missing_days": cfg.missing_days, "max_gap_hours": cfg.max_gap_hours})


def require_mounts(cfg):
    for root in cfg.storage_roots:
        try:
            probe = subprocess.run(["findmnt", "-n", "-t", "nfs,nfs4", "--mountpoint", str(root)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            if probe.returncode != 0 or not (root / "projects").is_dir():
                raise ValueError("storage unavailable")
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError("storage unavailable") from exc


def absent(path, cfg):
    if protected_target(path, cfg):
        return False
    try:
        Path(path).lstat()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def snapshot(cfg, now, mount_check):
    mount_check(cfg)
    groups = defaultdict(list)
    with closing(sqlite3.connect((cfg.registry_dir / "registry.sqlite").as_uri()+"?mode=ro",
                                 uri=True, timeout=2)) as db:
        db.execute("BEGIN")
        relocated = {r[0] for r in db.execute("select distinct old_path from relocation_candidates")}
        rows = db.execute("select agent,path,first_missing,last_seen from observations order by path,agent")
        for agent, path, first, last in rows:
            if agent not in ("codex", "claude", "omp", "opencode") or not isinstance(path, str):
                continue
            if type(first) is not int or type(last) is not int or not (0 <= first <= last <= now):
                continue
            if last-first < cfg.missing_days*86400 or now-last > cfg.max_gap_hours*3600:
                continue
            if path in relocated or not absent(path, cfg):
                continue
            groups[path].append({"agent": agent, "first_missing": first, "last_seen": last})
    result=[]
    for path, observations in sorted(groups.items()):
        item={"path": path, "observations": observations}
        result.append({"id": digest(item), **item})
    return result


def create_plan(cfg, *, now=None, mount_check=require_mounts):
    now = int(time.time()) if now is None else now
    payload={"version": VERSION, "mode": "review-only", "apply": False,
             "config_id": config_id(cfg), "created_at": now,
             "expires_at": now+TTL_SECONDS, "projects": snapshot(cfg, now, mount_check)}
    return {**payload, "plan_id": digest(payload)}


def check_plan(plan, cfg, now):
    if not isinstance(plan, dict):
        raise ValueError("invalid plan")
    payload={k:v for k,v in plan.items() if k!="plan_id"}
    if plan.get("plan_id")!=digest(payload) or plan.get("config_id")!=config_id(cfg):
        raise ValueError("plan changed")
    if plan.get("version")!=VERSION or plan.get("mode")!="review-only" or plan.get("apply") is not False:
        raise ValueError("invalid plan mode")
    start,end=plan.get("created_at"),plan.get("expires_at")
    if type(start) is not int or type(end) is not int or end!=start+TTL_SECONDS or not start<=now<end:
        raise ValueError("plan expired or invalid time")
    projects=plan.get("projects")
    if not isinstance(projects,list):
        raise ValueError("invalid projects")
    indexed={}
    for item in projects:
        if not isinstance(item,dict) or set(item)!={"id","path","observations"}:
            raise ValueError("invalid project")
        if item["id"]!=digest({"path":item["path"],"observations":item["observations"]}) or item["id"] in indexed:
            raise ValueError("invalid project ID")
        indexed[item["id"]]=item
    return indexed


def check_selection(plan, selected, cfg, now, mount_check):
    indexed=check_plan(plan,cfg,now)
    if not isinstance(selected,list) or not selected or any(not isinstance(s,str) for s in selected):
        raise ValueError("explicit selection required")
    if len(set(selected))!=len(selected) or any(s not in indexed for s in selected):
        raise ValueError("unknown or duplicate selection")
    live={x["id"]:x for x in snapshot(cfg,now,mount_check)}
    if any(live.get(s)!=indexed[s] for s in selected):
        raise ValueError("selected project changed; create a fresh plan")
    return sorted(selected)


def confirm(plan, selected, cfg, *, now=None, mount_check=require_mounts):
    now=int(time.time()) if now is None else now
    selected=check_selection(plan,selected,cfg,now,mount_check)
    payload={"version":VERSION,"mode":"review-only","apply":False,
             "plan_id":plan["plan_id"],"selected":selected,"confirmed_at":now,
             "expires_at":plan["expires_at"]}
    return {**payload,"receipt_id":digest(payload)}


def verify(plan, receipt, cfg, *, now=None, mount_check=require_mounts):
    now=int(time.time()) if now is None else now
    if not isinstance(receipt,dict):
        raise ValueError("invalid receipt")
    payload={k:v for k,v in receipt.items() if k!="receipt_id"}
    if receipt.get("receipt_id")!=digest(payload) or receipt.get("plan_id")!=plan.get("plan_id"):
        raise ValueError("receipt changed")
    if receipt.get("version")!=VERSION or receipt.get("mode")!="review-only" or receipt.get("apply") is not False:
        raise ValueError("invalid receipt mode")
    confirmed=receipt.get("confirmed_at")
    if type(confirmed) is not int or not plan.get("created_at",now+1)<=confirmed<=now or receipt.get("expires_at")!=plan.get("expires_at"):
        raise ValueError("invalid confirmation time")
    check_selection(plan,receipt.get("selected"),cfg,now,mount_check)
    return True


def read_json(path):
    with open(path,encoding="utf-8") as f:
        return json.load(f,object_pairs_hook=unique_keys)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    commands.add_parser("plan")
    approve=commands.add_parser("confirm")
    approve.add_argument("--plan",required=True)
    approve.add_argument("--project",action="append",required=True)
    validate=commands.add_parser("verify")
    validate.add_argument("--plan",required=True)
    validate.add_argument("--receipt",required=True)
    args=parser.parse_args()
    try:
        cfg=runtime_config()
        if args.command=="plan": result=create_plan(cfg)
        elif args.command=="confirm": result=confirm(read_json(args.plan),args.project,cfg)
        else: result={"verified":verify(read_json(args.plan),read_json(args.receipt),cfg),"apply":False}
    except (ValueError,OSError,sqlite3.Error,KeyError,TypeError) as exc:
        parser.exit(2,"review refused: "+type(exc).__name__+"\n")
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
