# Icarus

Build the autonomous growth team. Before launch, prove it can choose opportunities,
equip and test workers, rehearse execution, recover from failures and change the
next allocation. Campaigns test capabilities. Stop once the check passes. Examples
are optional. Product development belongs outside this project.

The build lead runs `python3 check.py start --show` before work. Read the current
decisions and name the capability and its observable test. Split independent
changes across builders. Compare worker methods blindly.

After each change and before expanding scope, run `python3 check.py review --show`.
Reread the decisions. If work has drifted, stop and return to the missing capability.
If the mandate changed, reconcile the task before starting a new checkpoint.

Before handoff run `python3 check.py finish --show`. Reread the decisions and check
what the tests and offline drill actually proved. Report remaining limitations.
Use `--show` only in a trusted private session. Keep private work and credentials
out of Git. Only the public question may enter research. External actions require
explicit approval.
