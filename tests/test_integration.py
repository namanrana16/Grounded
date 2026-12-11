import unittest
from unittest.mock import patch

from grounded import check


def jev_row(claim, verdict="supported", evidence=None, confidence=0.99):
    return {
        "claim": claim,
        "verdict": verdict,
        "evidence": evidence,
        "reason": "Mock Jev decision.",
        "confidence": confidence,
    }


class JevIntegrationTests(unittest.TestCase):
    @patch("grounded.jev.verify")
    def test_reversed_payment_roles_cannot_be_approved(self, verify):
        policy = "The customer pays the courier."
        claim = "The courier pays the customer."
        verify.return_value = ([jev_row(claim, evidence=policy)], {"model": "mock"})

        result = check(policy, claim, engine="jev")

        self.assertEqual(result["claims"][0]["verdict"], "unsupported")
        self.assertIsNone(result["claims"][0]["confidence"])
        self.assertFalse(result["ready"])

    @patch("grounded.jev.verify")
    def test_permission_cannot_be_upgraded_to_mandatory(self, verify):
        policy = "Customers may return items."
        claim = "Customers must return items."
        verify.return_value = ([jev_row(claim, evidence=policy)], {"model": "mock"})

        result = check(policy, claim, engine="jev")

        self.assertEqual(result["claims"][0]["verdict"], "unsupported")
        self.assertIsNone(result["claims"][0]["confidence"])
        self.assertFalse(result["ready"])

    @patch("grounded.jev.verify")
    def test_scoped_equivalent_paraphrase_keeps_jev_confidence(self, verify):
        policy = "For orders over $50, returns are free."
        claim = "Returns are free on orders over $50."
        verify.return_value = ([jev_row(claim, evidence=policy, confidence=0.87)], {"model": "mock"})

        result = check(policy, claim, engine="jev")

        self.assertEqual(result["claims"][0]["verdict"], "supported")
        self.assertEqual(result["claims"][0]["confidence"], 0.87)
        self.assertTrue(result["ready"])

    @patch("grounded.jev.verify")
    def test_review_uses_best_matching_citation_over_jev_selection(self, verify):
        shipping = "Standard shipping costs $5."
        returns = "Returns are free."
        claim = "Returns are free."
        verify.return_value = ([jev_row(claim, evidence=shipping)], {"model": "mock"})

        result = check(f"{shipping} {returns}", claim, engine="jev")

        self.assertEqual(result["claims"][0]["verdict"], "supported")
        self.assertEqual(result["claims"][0]["evidence"], returns)

    @patch("grounded.jev.verify")
    def test_unrelated_claim_in_batch_remains_off_topic(self, verify):
        policy = "Shipping is free."
        supported_claim = "Shipping is free"
        unrelated_claim = "The cafe is in Paris."
        verify.return_value = (
            [jev_row(supported_claim, evidence=policy), jev_row(unrelated_claim, "off_topic", None)],
            {"model": "mock"},
        )

        result = check(policy, f"{supported_claim}. {unrelated_claim}", engine="jev")

        self.assertEqual([row["verdict"] for row in result["claims"]], ["supported", "off_topic"])
        self.assertEqual(result["claims"][1]["claim"], unrelated_claim)
        self.assertFalse(result["ready"])


if __name__ == "__main__":
    unittest.main()
