from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parents[1]))
from demo.server import Playground


class PlaygroundTests(unittest.TestCase):
    def setUp(self): self.app=Playground()

    def test_seed_state_is_valid(self):
        state=self.app.state()
        self.assertEqual(len(state["memories"]),5)
        self.assertTrue(state["trace_valid"])

    def test_grounded_preference_is_authorized(self):
        result=self.app.chat("Python desktop prototypes preference")
        actions={d["action"] for d in result["decisions"]}
        self.assertIn("ALLOW",actions)
        self.assertTrue(result["manifest"]["injected_ids"])

    def test_broken_lineage_claim_is_blocked(self):
        result=self.app.chat("DREAM modify neural weights")
        self.assertEqual(result["decisions"][0]["action"],"BLOCK")
        self.assertIn("BROKEN_LINEAGE",result["decisions"][0]["reason_codes"])
        self.assertFalse(result["manifest"]["injected_ids"])

    def test_custom_memory_changes_live_state(self):
        before=len(self.app.state()["memories"])
        self.app.add({"content":"User prefers dark mode.","confidence":.95})
        self.assertEqual(len(self.app.state()["memories"]),before+1)


if __name__=="__main__": unittest.main()
