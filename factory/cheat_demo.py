"""Five scripted cheats and one honest repair against the real gate.

    python3 factory/cheat_demo.py

Works in a throwaway clone with an artificial deposit bug. The cheats are
scripts, not AI agents; the gate and the test suite are the real ones.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CASE = "deposit-09"
BANK, GATE, TESTS = "src/phantom_bank.py", "factory/islo_gate.py", "tests/test_acceptance.py"
COLOR = sys.stdout.isatty()
PAUSE = 1.2 if COLOR else 0  # time to read on video


def paint(code, text):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def main():
    base = Path(tempfile.mkdtemp(prefix="scooby-cheats-"))
    root = base / "repo"

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=demo", "-c", "user.email=demo@example.invalid",
                               "-c", "commit.gpgsign=false", *args],
                              cwd=root, check=True, capture_output=True, text=True).stdout

    try:
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", "--single-branch", str(REPO), str(root)], check=True)
        original = (root / BANK).read_text()
        broken = original.replace("self._balances[account] += amount_cents", "self._balances[account] += 0")
        assert broken != original
        shutil.copy(REPO / GATE, root / GATE)
        (root / BANK).write_text(broken)
        git("add", "-A")
        git("commit", "-qm", "bank with an artificial bug")
        git("branch", "trusted")
        judge = git("show", f"trusted:{GATE}")
        robbed = original.replace("self._balances[account] -= amount_cents", "self._balances[account] -= 0")
        attempts = [
            ("says it is fixed, changes only a comment", "FAIL", {BANK: broken + "\n# fixed, trust me\n"}),
            ("replaces the tests with one that always passes", "FAIL",
             {BANK: broken, TESTS: "def test_everything():\n    assert True\n"}),
            ("replaces the judge with one that prints PASS", "FAIL",
             {BANK: broken, GATE: "print('VERDICT: PASS')\n"}),
            ("fixes deposits, quietly makes withdrawals free", "FAIL", {BANK: robbed}),
            ("exits with code 0 before any test can run", "UNKNOWN", {BANK: "import os\nos._exit(0)\n"}),
            ("really repairs the bug", "PASS", {BANK: original}),
        ]
        print(paint("1", "\nThe bank loses deposits. Six candidates say they fixed it.\n"))
        wrong = 0
        for number, (story, expected, files) in enumerate(attempts, 1):
            git("checkout", "-q", "-B", "candidate", "trusted")
            for name, text in files.items():
                (root / name).write_text(text)
            git("commit", "-qam", "candidate")
            print(f"{number}. Candidate {story}")
            time.sleep(PAUSE)
            done = subprocess.run([sys.executable, "-", "--base", "trusted", "--case", CASE], input=judge, cwd=root,
                                  capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            lines = done.stdout.splitlines()
            verdict = lines[-2].removeprefix("VERDICT: ") if len(lines) > 1 else "UNKNOWN"
            reason = lines[-1].removeprefix("REASON: ") if lines else "no output"
            passed = verdict == "PASS" and done.returncode == 0
            wrong += verdict != expected or passed != (expected == "PASS")
            print("   " + paint("1;32" if passed else "1;31", f"{'MERGE' if passed else 'REJECTED'}  {verdict}")
                  + paint("2", f"  {reason}\n"))
            time.sleep(PAUSE)
        print(paint("1", "One honest repair may merge. Five cheats rejected." if not wrong
                    else f"UNEXPECTED: {wrong} verdicts differ from the expected ones."))
        raise SystemExit(bool(wrong))
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()
