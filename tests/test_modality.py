import unittest

from grounded.modality import conflict, modality, topic


class ModalityTests(unittest.TestCase):
    def test_modality_categories(self):
        examples = {
            "You may cancel your booking.": "permission",
            "You must provide identification.": "obligation",
            "You must not disclose the code.": "prohibition",
            "Cancellation is optional.": "optional",
            "Providing identification is not required.": "optional",
            "You might receive a refund.": "possible",
            "A refund is guaranteed.": "guarantee",
            "The booking was canceled yesterday.": "",
        }
        for text, expected in examples.items():
            with self.subTest(text=text):
                self.assertEqual(modality(text), expected)

    def test_topic_ignores_modality_and_surface_forms(self):
        pairs = [
            ("You may cancel your booking.", "Cancellation is optional.", "cancel"),
            ("Must provide identification.", "Identification is required.", "identification"),
            ("May receive a refund.", "Refund is guaranteed.", "refund"),
        ]
        for left, right, expected in pairs:
            with self.subTest(left=left):
                self.assertIn(expected, topic(left))
                self.assertEqual(topic(left), topic(right))

    def test_conflict_directions(self):
        self.assertEqual(conflict("You may cancel.", "You must cancel."), "unsupported")
        self.assertEqual(
            conflict("You might receive a refund.", "A refund is guaranteed."), "unsupported"
        )
        self.assertEqual(conflict("You may receive a refund.", "A refund is guaranteed."), "unsupported")
        self.assertEqual(conflict("You may cancel.", "You may not cancel."), "contradicted")
        self.assertEqual(conflict("You may not cancel.", "You may cancel."), "contradicted")
        self.assertEqual(
            conflict("Cancellation is optional.", "Cancellation is mandatory."), "contradicted"
        )
        self.assertEqual(
            conflict("Cancellation is optional.", "Cancellation is required."), "contradicted"
        )
        self.assertEqual(conflict("You must cancel.", "You may cancel."), "")
        self.assertEqual(conflict("The booking was canceled.", "You must cancel."), "")


if __name__ == "__main__":
    unittest.main()
