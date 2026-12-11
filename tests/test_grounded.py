import json
import os
import subprocess
import sys
import unittest
from unittest.mock import mock_open, patch

from grounded import check, config
from grounded.examples import EXAMPLES


class ReviewTests(unittest.TestCase):
    def test_original_examples(self):
        expected = [
            ["supported", "contradicted", "unsupported"],
            ["supported", "supported"],
            ["unsupported"],
            ["contradicted"],
            ["off_topic"],
        ]
        for example, labels in zip(EXAMPLES, expected):
            with self.subTest(example=example["name"]):
                result = check(example["reference"], example["answer"], example["required"])
                self.assertEqual([i["verdict"] for i in result["claims"]], labels)
                for item in result["claims"]:
                    if item["evidence"]:
                        self.assertIn(item["evidence"], example["reference"])

    def test_reply_gate_and_missing_fact(self):
        for demo in (e for e in EXAMPLES if "customer" in e):
            report = check(demo["reference"], demo["answer"], demo["required"])
            self.assertFalse(report["ready"])
            self.assertEqual(report["missing"], demo["required"][-1:])
            fixed = check(demo["reference"], demo["reference"], demo["required"])
            self.assertTrue(fixed["ready"])
            self.assertFalse(fixed["missing"])

    def test_only_explicit_obligations(self):
        full = "Pickup is free. A receipt is required."
        self.assertTrue(check(full, "Pickup is free.")["ready"])
        result = check(full, "Pickup is free.", ["A receipt is required."])
        self.assertFalse(result["ready"])
        self.assertEqual(result["missing"], ["A receipt is required."])

    def test_reject_empty_inputs(self):
        for ref, answer in [("", "Hi."), ("Hello.", "  "), ("Hi", "...")]:
            with self.assertRaises(ValueError):
                check(ref, answer)

    def test_customer_copy_is_blocked_on_mixed_claims(self):
        result = check("Shipping is free.", "Shipping is free. Pickup is free.")
        self.assertFalse(result["ready"])

    def test_cli_json(self):
        output = subprocess.check_output([sys.executable, "-m", "grounded", "demo", "--json"])
        self.assertEqual(len(json.loads(output)), 5)

    @patch.dict(os.environ, {}, clear=True)
    def test_read_only_named_setting(self):
        data = "IRRELEVANT=value\nTYPESAFE_API_KEY = 'test-value'\n"
        with patch("pathlib.Path.open", mock_open(read_data=data)):
            self.assertEqual(config.jev_key(), "test-value")
            self.assertNotIn("IRRELEVANT", os.environ)
            os.environ["TYPESAFE_API_KEY"] = "override"
            self.assertEqual(config.jev_key(), "override")
