import unittest

from grounded.roles import relation


class RelationTests(unittest.TestCase):
    def test_active_and_aliases(self):
        self.assertEqual(relation("The customer pays the courier."), ("customer", "pay", "courier"))
        self.assertEqual(relation("Buyers refund the shops."), ("customer", "refund", "shop"))

    def test_passive_reverses_roles(self):
        self.assertEqual(
            relation("The courier is paid by the customer."), ("customer", "pay", "courier")
        )
        self.assertEqual(
            relation("The buyer was refunded by the shops."), ("shop", "refund", "customer")
        )
        self.assertEqual(
            relation("The customer is charged by the store."), ("store", "charge", "customer")
        )
        self.assertEqual(
            relation("The courier was reimbursed by the companies."), ("company", "reimburse", "courier")
        )

    def test_negation_and_modals_do_not_change_roles(self):
        self.assertEqual(
            relation("The courier never pays the customers."), ("courier", "pay", "customer")
        )
        self.assertEqual(
            relation("The store may not refund the buyer."), ("store", "refund", "customer")
        )
        self.assertEqual(
            relation("The courier will never pay the customer."), ("courier", "pay", "customer")
        )
        self.assertEqual(
            relation("The buyers can be reimbursed by the shop."), ("shop", "reimburse", "customer")
        )

    def test_prepositional_pay(self):
        self.assertEqual(relation("The customer pays to the couriers."), ("customer", "pay", "courier"))
        self.assertEqual(relation("We will pay them."), ("we", "pay", "they"))
        self.assertEqual(
            relation("The supplier can reimburse the retailer."), ("supplier", "reimburse", "retailer")
        )

    def test_rejects_mentions_without_a_relation(self):
        for text in (
            "Refunds are available to customers.",
            "The customer payment is due tomorrow.",
            "The courier and customer arrived.",
            "The shop may offer refunds.",
        ):
            with self.subTest(text=text):
                self.assertIsNone(relation(text))


if __name__ == "__main__":
    unittest.main()
