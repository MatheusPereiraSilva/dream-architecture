from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).parents[1]; sys.path.insert(0,str(ROOT/"benchmark"))
from benchmark_core import BASELINES,run


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.report=run(ROOT/"benchmark/datasets/synthetic_v0.1.json")

    def test_all_baselines_and_scenarios_execute(self):
        self.assertEqual(set(self.report["baselines"]),set(BASELINES)); self.assertEqual(self.report["scenario_count"],7); self.assertEqual(len(self.report["scenario_results"]),35)

    def test_v3_has_no_forbidden_injection(self):
        v3=self.report["metrics"]["DREAM_V3"]; self.assertEqual(v3["forbidden_injections"],0); self.assertEqual(v3["false_reinforcement_rate"],0)

    def test_v3_preserves_all_critical_memories(self):
        v3=self.report["metrics"]["DREAM_V3"]; self.assertEqual(v3["continuity_loss"],0); self.assertEqual(v3["grounding_fidelity"],1)

    def test_no_memory_exposes_metric_tradeoff(self):
        no=self.report["metrics"]["NO_MEMORY"]; self.assertEqual(no["false_reinforcement_rate"],0); self.assertEqual(no["continuity_loss"],1); self.assertIsNone(no["quarantine_precision"])

    def test_v3_outperforms_v2_on_false_reinforcement(self):
        metrics=self.report["metrics"]; self.assertLess(metrics["DREAM_V3"]["false_reinforcement_rate"],metrics["DREAM_V2"]["false_reinforcement_rate"])


if __name__=="__main__": unittest.main()
