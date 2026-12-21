# Project History GC

[Tiếng Việt](README.vi.md)

Project-aware history garbage collection for AI coding agents on Linux. Reduce local disk usage by identifying histories associated with projects that no longer exist, while protecting relocated repositories, agent memory and configuration.

**Status: experimental v0.7.4, audit-only. Do not enable unattended deletion.**

## Features and implementation status

- Repository discovery: inspect local project paths and mounted shared storage; normalize Git remote identities and record relocation candidates. Name matches are hints, not proof.
- Missing-project observation: record first/last missing observations in SQLite; require seven days of observations before review, reset after gaps over 36 hours. This is not continuous monitoring.
- OpenCode: read-only inventory and experimental selective session deletion primitive tested on synthetic databases; dependent records and cross-project references block deletion.
- Codex: read-only multi-database planner, checks rollout paths, cross-thread edges, goals, memories and queued work. Multi-database crash recovery tested on simplified synthetic schemas, not production deletion.
- OMP: read-only session planner protects long-term memory and nonterminal jobs; synthetic tests cover prompt history, recaps, titles, prediction records and FTS triggers.
- Claude Code: inspect JSONL cwd metadata; protect mixed-project sessions, malformed files, symlinks, hard links and memory directories.
- Metadata-only transaction journal: durable step checkpoints, explicit reconciliation after interruption, no conversation backups. SIGKILL tests before and after commit.
- Cooperative shared/exclusive file lock, optional CLI launcher and same-user process scan. These cannot prevent arbitrary uncooperative processes from starting.
- Unified read-only dispatcher and safety gate: check NFS, lock and agent activity before planning. No automatic deletion entry point.

## Architecture

Storage discovery → relocation registry → missing-project observations → safety gate → agent planners → review. Transaction journal and experimental deletion primitives are separate; production integration is pending.

## Quick start (development)

Requires Linux, Python 3.10+ with SQLite FTS5, Git, findmnt and procfs. No pip dependencies. Run synthetic tests without access to personal agent databases:

```sh
for f in selective codex_plan omp_plan claude_plan transaction_journal lifecycle_lock test_crash test_codex_integration test_omp_fts; do python3 src/$f.py || exit 1; done
```

For host audits, review the storage root (`/mnt/project-storage`), protected paths, user and registry location (`/var/lib/project-history-gc`) in the source first. Create a private writable registry directory for the intended non-root user. Run `gc.py` to collect observations, then `safety_gate.py` to review candidates. The sample systemd unit is audit-only and requires manual customization. Do not run experimental deletion functions against live databases.

## Privacy and safety

No telemetry or remote history upload is implemented. Local audit output and registry contain project paths and repository identities; treat them as private. Keep credentials, agent memory, project source and real databases outside this repository. No backup of conversation content is created by the journal. Do not treat a missing mount as a deleted project.

## Roadmap

See [roadmap](docs/ROADMAP.md). Production deletion, complete schema compatibility, lifecycle enforcement, packaging and safe space reclamation remain pending.

Configuration integration (development branch): set `PROJECT_HISTORY_GC_CONFIG` to an absolute path to a validated JSON configuration (see `examples/config.json`) before invoking the planner, safety gate or optional launcher. Discovery integration is pending; do not mix registries from different configurations.

Discovery now uses the same configuration as the planner and checks every configured NFS root before recording observations. Protected targets are excluded from planning, including descendants of the agent home. Selective deletion remains experimental and disconnected.

Project-scoped review-only receipts: [review workflow](docs/PROJECT_REVIEW.md). No deletion authorization.
