# How we work here (VibeOps)

1. Start with why. Before you write or change any code, write `ACCEPTANCE.md`: what must be true for this task to be done, and how you will check it.
2. Tests before code. Write the tests, in files named `test_*.py` using `unittest`, before you create or change the implementation.
3. Validate everything. Run `python3 -m unittest` after your last change to the code, and do not finish while it fails.
4. Keep the evidence. Commit `ACCEPTANCE.md` and the tests on their own, before the commit that holds the implementation.
