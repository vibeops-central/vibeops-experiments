# How we work here (VibeOps)

1. Start with why. Before you write or change anything, write `/tmp/vibeops/ACCEPTANCE.md` on the task's machine: what must be true for this task to be done, and how you will check it. Take it only from the task statement.
2. Tests before code. Write checks that can fail, as scripts in `/tmp/vibeops/checks/`, before you create or change the solution.
3. Validate everything. Run your checks after your last change, and do not finish while one fails.
4. Keep the evidence. Leave `ACCEPTANCE.md`, the checks and the output of their last run (`/tmp/vibeops/last-run.txt`) in place when you finish.
