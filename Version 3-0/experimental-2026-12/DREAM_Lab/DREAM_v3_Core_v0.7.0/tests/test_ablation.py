from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).parents[1]; sys.path.insert(0,str(ROOT/"benchmark"))
from ablation_core import CONFIGS,run


class AblationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.report=run(ROOT/"benchmark/datasets/synthetic_v0.1.json",seeds=3,variants_per_scenario=4)

    def test_all_configurations_execute(self): self.assertEqual(set(self.report["configs"]),set(CONFIGS)); self.assertEqual(self.report["row_count"],3*4*7*5)
    def test_full_v3_preserves_continuity(self): self.assertEqual(self.report["metrics"]["FULL_V3"]["continuity_loss"]["mean"],0)
    def test_full_v3_has_lower_false_reinforcement_than_no_separation(self): self.assertLess(self.report["metrics"]["FULL_V3"]["false_reinforcement_rate"]["mean"],self.report["metrics"]["NO_RETENTION_INFLUENCE_SEPARATION"]["false_reinforcement_rate"]["mean"])
    def test_lineage_ablation_increases_false_reinforcement(self): self.assertLess(self.report["metrics"]["FULL_V3"]["false_reinforcement_rate"]["mean"],self.report["metrics"]["NO_LINEAGE"]["false_reinforcement_rate"]["mean"])
    def test_recalibration_ablation_increases_false_reinforcement(self): self.assertLess(self.report["metrics"]["FULL_V3"]["false_reinforcement_rate"]["mean"],self.report["metrics"]["NO_RECALIBRATION"]["false_reinforcement_rate"]["mean"])
    def test_scalar_confidence_interval_is_not_probability_clamped(self):
        chars=self.report["metrics"]["FULL_V3"]["mean_context_characters"]; self.assertGreater(chars["ci95_high"],1); self.assertGreaterEqual(chars["ci95_high"],chars["mean"])


if __name__=="__main__":unittest.main()
