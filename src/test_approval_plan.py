"""Synthetic tests for project-scoped review receipts; no live history."""
import copy
import sqlite3
import tempfile
import unittest
from pathlib import Path

from config import Config
from approval_plan import create_plan, confirm, verify


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.registry = self.root / "registry"
        self.registry.mkdir()
        self.cfg = Config((self.root / "storage",), (self.root / "protected",),
                          self.root / "home", self.registry, 7, 36)
        self.now = 2_000_000_000
        self.a = str(self.root / "orphan-a")
        self.b = str(self.root / "orphan-b")
        self.db = self.registry / "registry.sqlite"
        with sqlite3.connect(self.db) as c:
            c.execute("create table observations(agent text,path text,first_missing integer,last_seen integer,primary key(agent,path))")
            c.execute("create table relocation_candidates(agent text,old_path text,new_path text,identity text,last_seen integer)")
            for agent, path in (("codex", self.a), ("omp", self.a), ("claude", self.b)):
                c.execute("insert into observations values(?,?,?,?)", (agent,path,self.now-8*86400,self.now-10))
        self.mount = lambda cfg: None

    def plan(self):
        return create_plan(self.cfg, now=self.now, mount_check=self.mount)

    def test_select_only_one_project(self):
        p = self.plan()
        self.assertEqual(len(p["projects"]), 2)
        a = next(x for x in p["projects"] if x["path"] == self.a)
        self.assertEqual(len(a["observations"]), 2)
        r = confirm(p, [a["id"]], self.cfg, now=self.now+1, mount_check=self.mount)
        self.assertEqual(r["selected"], [a["id"]])
        self.assertFalse(r["apply"])
        self.assertTrue(verify(p, r, self.cfg, now=self.now+2, mount_check=self.mount))

    def test_exclusions(self):
        Path(self.a).mkdir()
        with sqlite3.connect(self.db) as c:
            c.execute("insert into relocation_candidates values(?,?,?,?,?)",("claude",self.b,"/moved",None,self.now))
            for path, first,last in ((str(self.root/"future"), self.now-8*86400,self.now+1),(str(self.root/"stale"),self.now-10*86400,self.now-40*3600),(str(self.root/"protected"/"child"),self.now-8*86400,self.now-10)):
                c.execute("insert into observations values(?,?,?,?)",("codex",path,first,last))
        self.assertEqual(self.plan()["projects"], [])

    def test_reject_unknown_tamper_expiry(self):
        p = self.plan()
        cid = p["projects"][0]["id"]
        for ids in ([], ["unknown"], [cid,cid]):
            with self.assertRaises(ValueError):
                confirm(p,ids,self.cfg,now=self.now+1,mount_check=self.mount)
        bad=copy.deepcopy(p);bad["projects"][0]["path"]="/changed"
        with self.assertRaises(ValueError):
            confirm(bad,[cid],self.cfg,now=self.now+1,mount_check=self.mount)
        with self.assertRaises(ValueError):
            confirm(p,[cid],self.cfg,now=self.now+3601,mount_check=self.mount)

    def test_reject_changed_registry_and_reappearance(self):
        p=self.plan(); cid=p["projects"][0]["id"]
        r=confirm(p,[cid],self.cfg,now=self.now+1,mount_check=self.mount)
        with sqlite3.connect(self.db) as c:
            c.execute("update observations set last_seen=last_seen+1 where path=?",(p["projects"][0]["path"],))
        with self.assertRaises(ValueError):
            verify(p,r,self.cfg,now=self.now+2,mount_check=self.mount)
        p=self.plan(); cid=p["projects"][0]["id"]
        Path(p["projects"][0]["path"]).mkdir()
        with self.assertRaises(ValueError):
            confirm(p,[cid],self.cfg,now=self.now+2,mount_check=self.mount)

    def test_receipt_tampering_and_config_change(self):
        p=self.plan(); cid=p["projects"][0]["id"]
        r=confirm(p,[cid],self.cfg,now=self.now+1,mount_check=self.mount)
        bad=copy.deepcopy(r); bad["apply"]=True
        with self.assertRaises(ValueError):
            verify(p,bad,self.cfg,now=self.now+2,mount_check=self.mount)
        other=Config(self.cfg.storage_roots,self.cfg.protected_roots,self.cfg.agent_home,
                     self.cfg.registry_dir,8,36)
        with self.assertRaises(ValueError):
            confirm(p,[cid],other,now=self.now+2,mount_check=self.mount)

    def test_mount_failure_refuses(self):
        def unavailable(cfg):
            raise ValueError("mount unavailable")
        with self.assertRaises(ValueError):
            create_plan(self.cfg,now=self.now,mount_check=unavailable)

if __name__ == "__main__":
    unittest.main()
