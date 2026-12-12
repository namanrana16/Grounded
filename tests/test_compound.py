import unittest

from grounded.split import claims, sentences


class CompoundClaimTests(unittest.TestCase):
    def test_splits_independent_clauses_after_comma(self):
        text = "Staff may work remotely on Fridays, and the office closes at noon."
        self.assertEqual(
            claims(text),
            ["Staff may work remotely on Fridays", "the office closes at noon"],
        )

    def test_inherits_simple_subject_for_second_predicate(self):
        text = "A household may have one dog or one cat and pays a refundable $200 pet deposit."
        self.assertEqual(
            claims(text),
            [
                "A household may have one dog or one cat",
                "A household pays a refundable $200 pet deposit",
            ],
        )

    def test_splits_parallel_quantified_measures(self):
        text = "The standard plan includes 10 user seats and 100 GB of storage."
        self.assertEqual(
            claims(text),
            [
                "The standard plan includes 10 user seats",
                "The standard plan includes 100 GB of storage",
            ],
        )

    def test_keeps_lists_ranges_conditions_and_sentence_evidence(self):
        text = "For teams of 2-5, the plan includes seats, storage, and support."
        self.assertEqual(claims(text), [text])
        self.assertEqual(sentences(text), [text])
        conditional = "If the item is unused and the receipt is included, a refund is available."
        self.assertEqual(claims(conditional), [conditional])
        self.assertEqual(claims("The room holds 3 and 5 people."), ["The room holds 3 and 5 people."])
        self.assertEqual(
            claims("Members may order and pay online."), ["Members may order and pay online."]
        )

    def test_shared_conditions_and_ranges_are_retained(self):
        for text in (
            "Returns are accepted if the item is unused and the receipt is included.",
            "A subscription includes 2 seats and 5 reports for members only.",
            "The plan includes between 3 and 5 users.",
            "The plan does not include 2 seats and 5 reports.",
        ):
            self.assertEqual(claims(text), [text])

    def test_sentence_split_preserves_curly_quote_punctuation(self):
        text = "She said, ‘Refunds are available.’ The policy ends here."
        self.assertEqual(
            sentences(text), ["She said, ‘Refunds are available.’", "The policy ends here."]
        )

    def test_preserves_existing_independent_clause_and_simple_and_behavior(self):
        self.assertEqual(
            claims("Returns are free and shipping takes 5 days."),
            ["Returns are free", "shipping takes 5 days"],
        )
        self.assertEqual(claims("Returns are free and easy."), ["Returns are free and easy."])


if __name__ == "__main__":
    unittest.main()
