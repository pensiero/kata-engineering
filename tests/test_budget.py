"""Word budgets for what agents load. Adding means removing: raise a ceiling
only by lowering another, or by deleting something.

    python3 -m unittest discover -s tests
"""

import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Words as `wc -w` counts them, frontmatter included (the description is
# loaded whether or not the skill is).
BUDGETS = {
    "KATA.md": 650,
    "skills/kata-init/SKILL.md": 350,
    "skills/project-kickoff/SKILL.md": 500,
    "skills/project-kickoff/reference/knowledge-base.md": 500,
    "skills/research/SKILL.md": 600,
    "skills/review/SKILL.md": 700,
    "skills/tracker/SKILL.md": 1700,
    "skills/tracker/reference/schema.md": 2250,
}

OWNER = Path(os.environ.get("KATA_HOME", Path.home() / ".kata")) / "OWNER.md"
OWNER_BUDGET = 250


def words(path):
    return len(path.read_text(encoding="utf-8").split())


class Budget(unittest.TestCase):
    def test_every_file_within_its_budget(self):
        for rel, ceiling in BUDGETS.items():
            with self.subTest(rel):
                self.assertLessEqual(words(ROOT / rel), ceiling, f"{rel} is over its budget")

    def test_every_skill_file_has_a_budget(self):
        loaded = list(ROOT.glob("skills/*/SKILL.md")) + list(ROOT.glob("skills/*/reference/*.md"))
        missing = [str(p.relative_to(ROOT)) for p in loaded if str(p.relative_to(ROOT)) not in BUDGETS]
        self.assertEqual(missing, [], "give each a budget, paid for by a cut elsewhere")

    def test_no_budget_for_a_file_that_is_gone(self):
        gone = [rel for rel in BUDGETS if not (ROOT / rel).is_file()]
        self.assertEqual(gone, [])

    @unittest.skipUnless(OWNER.is_file(), "no owner file on this machine")
    def test_owner_file_within_budget(self):
        self.assertLessEqual(words(OWNER), OWNER_BUDGET)


if __name__ == "__main__":
    unittest.main()
