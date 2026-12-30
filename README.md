# Backup integrity and Linux access controls

**Rifat Abuelenin · Independent cybersecurity lab · Python 3.12**

All 48 restored files matched their original SHA-256 digests. **24 had different permissions.** A recovery decision based on file contents alone would have missed every one of those changes.

[Read the assessment (PDF)](Recovery_Control_Review.pdf) · [Inspect the results](r1/evidence/summary.csv) · [Browse file-level evidence](r1/evidence/checks.csv)

![Comparison of default extraction and corrected recovery](Recovery_Before_After.png)

## What changed during recovery?

The test compared Python ZIP extraction with a second restore that reapplied file modes from a trusted pre-backup inventory. The lab used generated files under a private directory on Linux.

| Original mode | After default extraction | Files | Observation |
| --- | --- | ---: | --- |
| 0600 | 0644 | 12 | Group and other read bits appeared. Actual access by another user was not tested. |
| 0444 | 0644 | 12 | The owner could open previously read-only files for writing. |
| 0644 | 0644 | 24 | Permissions matched the baseline. |

**Release decision** — Hold the default restore. After reapplying the recorded modes, all 48 files passed the inventory, content, permission and owner-write checks. The test also held five deliberate changes involving modified, missing or extra files, permission drift and an altered archive. The archive check stopped extraction before any file comparison.

## Review the evidence

- Compare [run 1](r1/evidence/checks.csv) with [run 2](r2/evidence/checks.csv). All 289 comparison rows agreed.
- Check the [original inventory](r1/evidence/baseline.csv) and [execution details](r1/evidence/run.json).
- Download [the interactive dashboard](Recovery_Evidence.html) and open it locally in a browser. It displays recorded results offline.

## Reproduce the assessment

Use a fresh working copy on Linux with Python 3.12, a non-root user and ordinary POSIX permissions without inherited custom ACLs. No external packages are needed.

```bash
python3 verify.py
python3 restore_check.py
python3 verify.py r1/evidence evidence
```

The first command compares both saved runs. The second creates generated fixtures and a new evidence directory. The last checks the new results against the first run. Use a fresh directory for each repeat.



## Testing & Validation

Backup integrity and access controls were tested through two independent lab executions, covering 48 files and 289 comparisons per run.

- 48/48 file contents verified using SHA-256.
- 24 permission mismatches identified.
- 100% permission alignment achieved after remediation.
- All five deliberate fault scenarios detected.
- Consistent results across both test runs.

Testing was conducted in a controlled Linux environment to verify backup integrity, file permissions, and recovery consistency across both test runs.
