import unittest

from grounded.rules import claims, classify, sentences


class SentenceAndClaimTests(unittest.TestCase):
    def test_no_invented_prefix_or_merged_lines(self):
        self.assertEqual(
            claims("Returns close within 30 days and shipping is free."),
            ["Returns close within 30 days", "shipping is free"],
        )
        self.assertEqual(
            claims("Pickup is free\nDelivery costs $4"), ["Pickup is free", "Delivery costs $4"]
        )

    def test_sentences_keep_original_quotes_and_punctuation(self):
        text = 'The policy says, "Returns are free." Shipping takes 5 days.'
        self.assertEqual(
            sentences(text), ['The policy says, "Returns are free."', "Shipping takes 5 days."]
        )

    def test_split_independent_clauses_but_keep_simple_and(self):
        self.assertEqual(
            claims("Returns are free and shipping takes 5 days."),
            ["Returns are free", "shipping takes 5 days"],
        )
        self.assertEqual(claims("Returns are free and easy."), ["Returns are free and easy."])


class ClassificationTests(unittest.TestCase):
    def check(self, policy, claim, verdict):
        result = classify(policy, claim)
        self.assertEqual(result["verdict"], verdict)
        self.assertEqual(set(result), {"claim", "verdict", "evidence", "reason"})
        self.assertTrue(result["reason"])
        if verdict != "off_topic":
            self.assertIn(result["evidence"], policy)

    def test_supports_policy_sentence_verbatim(self):
        policy = ["Customers may return items within 30 days without a fee."]
        result = classify(policy, "Returns are free within 30 days.")
        self.assertEqual(result["verdict"], "supported")
        self.assertEqual(result["evidence"], policy[0])

    def test_scope_and_qualifiers(self):
        self.check(["Returns are free, but shipping is not."], "Returns are free.", "supported")
        self.check(["Standard shipping is free."], "Shipping is free.", "unsupported")
        self.check(["Orders ship after payment."], "Orders ship before payment.", "contradicted")
        self.check(["Refunds take 3 business days."], "Refunds take 3 days.", "unsupported")
        self.check(["Delivery costs $5."], "Delivery is free.", "contradicted")
        self.check(["Shipping takes 3 weeks."], "Shipping takes 3 days.", "contradicted")

    def test_contradicts_negation_and_number(self):
        self.check(["Shipping takes 5 days."], "Shipping takes 3 days.", "contradicted")
        self.check(["Returns are not accepted."], "Returns are accepted.", "contradicted")

    def test_qualifier_and_condition_are_conservative(self):
        self.check(
            ["Shipping may take 5 days."], "Shipping is guaranteed to take 5 days.", "unsupported"
        )
        self.check(["For orders over $50, returns are free."], "Returns are free.", "unsupported")

    def test_missing_detail_and_unrelated_claim(self):
        self.check(["Shipping is available."], "Shipping takes 5 days.", "unsupported")
        self.check(["Returns are free."], "The store is located in Paris.", "off_topic")


if __name__ == "__main__":
    unittest.main()
