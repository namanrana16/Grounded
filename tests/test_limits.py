import unittest

from grounded.limits import omission


class OmissionTests(unittest.TestCase):
    def test_eligibility_audience(self):
        self.assertTrue(omission("Members receive free delivery", "Delivery is free"))
        self.assertTrue(omission("Only new customers may use the offer", "Customers may use the offer"))
        self.assertTrue(omission("Free shipping on orders over $50", "Shipping is free"))
        self.assertTrue(omission("Only in-store purchases qualify", "Purchases qualify"))

    def test_conditional_and_deadline(self):
        self.assertTrue(
            omission(
                "If purchased online, items may be returned within 30 days", "Items may be returned"
            )
        )
        self.assertTrue(
            omission("All members can return items within 30 days", "All members can return items")
        )
        self.assertTrue(
            omission(
                "Returns are accepted only if unused and accompanied by a receipt",
                "Returns are accepted",
            )
        )

    def test_equivalent_conditions_are_not_omissions(self):
        self.assertEqual(
            omission("Free shipping on orders over $50", "Free shipping on orders above $50"), ""
        )
        self.assertEqual(
            omission(
                "Unused items with receipt may be returned within 30 days",
                "Unused item with a receipt may be returned within 30 days",
            ),
            "",
        )
        self.assertEqual(omission("Book 24 hours in advance", "Book at least a day ahead"), "")
        self.assertEqual(
            omission("Members receive free delivery", "Membership includes free delivery"), ""
        )
        source = "Returns are accepted within 30 days if the item is unused and the receipt is included."
        claim = "You can return an unused item with its receipt within 30 days."
        self.assertEqual(omission(source, claim), "")

    def test_hours_of_operation_are_not_a_deadline(self):
        self.assertEqual(omission("The office opens at 8 a.m.", "The office opens at eight."), "")
        self.assertTrue(omission("Reply by 8 a.m.", "Reply today."))

    def test_unrestricted_statement(self):
        self.assertEqual(omission("Delivery is free", "Delivery is free"), "")
        self.assertEqual(
            omission("Items may be returned within 30 days", "Items may be returned within 30 days"), ""
        )


if __name__ == "__main__":
    unittest.main()
