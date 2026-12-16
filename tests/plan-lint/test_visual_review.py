import json
import runpy
import tempfile
import unittest
from pathlib import Path

review = runpy.run_path(str(Path(__file__).resolve().parents[2] / "skills/power-plans/scripts/visual_review.py"))


class VisualReview(unittest.TestCase):
    def test_decision(self):
        for mode in ("simples", "independente"):
            self.assertEqual(review["decision"](f"Fidelidade visual: {mode} | motivo"), mode)
        for line in ("", "simples", "não | motivo", "independente | pendente"):
            with self.assertRaises(ValueError):
                review["decision"]("Fidelidade visual: " + line)

    def test_single_round(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            pair = dict(reference="one", product="two", detail="23 → 23")
            for name in ("one", "two"):
                (folder / name).write_text(name)
            item = dict(pair, status="adaptação")
            report = dict(round=1, reviewer="R", model="M", candidate="a", result="PASSOU", items={"V1": item})
            end = dict(coordinator="C", reviewed="a", candidate="a", resolved={})

            def check():
                for name, data in (("fidelidade", report), ("fecho-visual", end)):
                    (folder / (name + ".json")).write_text(json.dumps(data))
                review["check"](folder, end["candidate"], {"V1"}, "M")

            check()
            for key, value in (("model", "wrong"), ("reviewer", "C"), ("round", 2), ("items", {})):
                old = report[key]
                report[key] = value
                self.assertRaises(ValueError, check)
                report[key] = old
            item["status"] = "diverge"
            self.assertRaises(ValueError, check)
            report["result"] = "CORREÇÕES NECESSÁRIAS"
            self.assertRaises(ValueError, check)
            end["resolved"]["V1"] = pair
            self.assertRaises(ValueError, check)
            end["candidate"] = "b"
            check()
            report["result"] = "INCOMPLETO"
            item["status"] = "incompleto"
            check()
            (folder / "two").unlink()
            self.assertRaises(ValueError, check)
