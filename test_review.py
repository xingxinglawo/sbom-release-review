from datetime import date
from pathlib import Path
import unittest

from review import assess, read


def fixture(name):
    return read(Path(__file__).with_name("examples") / f"{name}.json")


class ReviewTests(unittest.TestCase):
    def test_expired_transitive_exception_blocks(self):
        report=assess(fixture("baseline"),fixture("candidate"),fixture("policy"),date(2026,12,1))
        self.assertEqual(report["decision"],"BLOCK")
        item=report["findings"][0]
        self.assertEqual((item["relationship"],item["ticket"],item["exception_expired"]),
                         ("transitive","APPROVAL-57",True))
        self.assertEqual(len(report["changes"]["version_changes"]),2)

    def test_exception_before_expiry_and_replacement(self):
        report=assess(fixture("baseline"),fixture("candidate"),fixture("policy"),date(2026,11,27))
        self.assertEqual((report["decision"],report["counts"]["WAIVED"]),("PASS",1))
        fixed=assess(fixture("baseline"),fixture("accepted"),fixture("policy"),date(2026,12,1))
        self.assertEqual((fixed["decision"],fixed["findings"]),("PASS",[]))

    def test_unknown_license_and_unlinked_components_require_review(self):
        candidate=fixture("accepted")
        candidate["components"][1].pop("licenses")
        candidate["dependencies"][1]["dependsOn"]=[]
        report=assess(fixture("baseline"),candidate,fixture("policy"),date(2026,12,1))
        self.assertEqual(report["decision"],"REVIEW")
        self.assertGreaterEqual(report["counts"]["REVIEW"],2)

    def test_dependency_cycles_terminate_and_unknown_refs_fail(self):
        candidate=fixture("accepted")
        candidate["dependencies"].append({"ref":"parser","dependsOn":["sdk"]})
        self.assertEqual(assess(fixture("baseline"),candidate,fixture("policy"),date(2026,12,1))["decision"],"PASS")
        candidate["dependencies"][0]["dependsOn"].append("missing")
        with self.assertRaises(ValueError):
            assess(fixture("baseline"),candidate,fixture("policy"),date(2026,12,1))


if __name__=="__main__":
    unittest.main(verbosity=2)
