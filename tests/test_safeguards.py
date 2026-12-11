"""Release regressions exercised through the same public entry point as the UI."""

import unittest
from unittest.mock import patch

from grounded import check


class SafeguardTests(unittest.TestCase):
    def test_reversed_roles_and_permissions(self):
        for policy, draft in [
            ("The customer pays the courier.", "The courier pays the customer."),
            ("The shop refunds the buyer.", "The buyer refunds the shop."),
            ("You may cancel your booking.", "You must cancel your booking."),
            ("You may receive a refund.", "A refund is guaranteed."),
        ]:
            with self.subTest(policy=policy):
                result = check(policy, draft)
                self.assertEqual(result["claims"][0]["verdict"], "unsupported")
                self.assertFalse(result["ready"])

    def test_selects_direct_conflict_in_either_order(self):
        for background, conflict, draft in [
            (
                "The customer pays the courier.",
                "The courier never pays the customer.",
                "The courier pays the customer.",
            ),
            (
                "You may cancel your booking.",
                "Cancellation is optional.",
                "You must cancel your booking.",
            ),
        ]:
            for policy in (background + " " + conflict, conflict + " " + background):
                with self.subTest(policy=policy):
                    row = check(policy, draft)["claims"][0]
                    self.assertEqual(row["verdict"], "contradicted")
                    self.assertEqual(row["evidence"], conflict)

    def test_equivalent_forms_are_allowed(self):
        for policy, draft in [
            ("The shop refunds the buyer.", "The buyer is refunded by the shop."),
            ("You may cancel your booking.", "You can cancel your booking."),
            (
                "Customers may return items within 30 days.",
                "Customers are permitted to return items within 30 days.",
            ),
            (
                "Customers may return items within 30 days.",
                "Customers are allowed to return items within 30 days.",
            ),
            ("You must provide identification.", "Identification is required."),
            ("A receipt is required.", "A receipt is required."),
        ]:
            with self.subTest(policy=policy):
                self.assertTrue(check(policy, draft)["ready"])

    def test_high_confidence_cannot_erase_policy_limits(self):
        for policy, draft in [
            ("Members receive free delivery.", "Delivery is free."),
            ("All members can return items within 30 days.", "All members can return items."),
        ]:
            with self.subTest(policy=policy):
                row = {
                    "claim": draft,
                    "verdict": "supported",
                    "evidence": policy,
                    "reason": "Match",
                    "confidence": 0.99,
                }
                with patch("grounded.jev.verify", return_value=([row], {"input_tokens": 123})):
                    report = check(policy, draft, [draft], engine="jev")
                self.assertFalse(report["ready"])
                self.assertEqual(report["missing"], [draft])
                self.assertEqual(report["usage"]["input_tokens"], 123)
                guarded = report["claims"][0]
                self.assertEqual(guarded["verdict"], "unsupported")
                self.assertEqual(guarded["evidence"], policy)
                self.assertIsNone(guarded["confidence"])

    def test_more_directional_controls(self):
        for subject, verb, obj in [
            ("agency", "pays", "contractor"),
            ("hotel", "reimburses", "guest"),
            ("seller", "charges", "buyer"),
            ("shop", "refunds", "customer"),
        ]:
            with self.subTest(verb=verb):
                policy = f"The {subject} {verb} the {obj}."
                self.assertTrue(check(policy, policy)["ready"])
                self.assertFalse(check(policy, f"The {obj} {verb} the {subject}.")["ready"])

    def test_jev_preserves_equivalent_or_weaker_supported_time_bounds(self):
        for policy, draft in [
            ("Delivery takes at most 3 days.", "Delivery takes at most 5 days."),
            ("Book at least 24 hours in advance.", "Book at least a day ahead."),
            (
                "You may return unopened items within 30 days.",
                "Unopened items have a thirty-day return window.",
            ),
        ]:
            with self.subTest(policy=policy):
                row = {
                    "claim": draft,
                    "verdict": "supported",
                    "evidence": policy,
                    "reason": "Match",
                    "confidence": 0.93,
                }
                with patch("grounded.jev.verify", return_value=([row], {})):
                    self.assertTrue(check(policy, draft, engine="jev")["ready"])

    def test_omitted_deadlines_and_qualifiers(self):
        for policy, draft in [
            ("Returns are accepted until June 30.", "Returns are accepted."),
            ("A premium membership includes delivery.", "Membership includes delivery."),
            ("Refunds require a receipt.", "Refunds are available."),
            ("Orders over $50 qualify for free shipping.", "Shipping is free."),
            ("If the account is verified, withdrawals are free.", "Withdrawals are free."),
        ]:
            with self.subTest(policy=policy):
                row = {
                    "claim": draft,
                    "verdict": "supported",
                    "evidence": policy,
                    "reason": "Match",
                    "confidence": 1,
                }
                with patch("grounded.jev.verify", return_value=([row], {})):
                    self.assertFalse(check(policy, draft, engine="jev")["ready"])
                self.assertFalse(check(policy, draft)["ready"])

    def test_handoff_location_and_deadline_must_both_survive(self):
        policy = "Loaned tablets must be returned to the service counter by 6 pm."
        for draft in (
            "Return the loaned tablet by 6 pm.",
            "Return the loaned tablet to the service counter.",
            "Return the loaned tablet to the reception desk by 6 pm.",
        ):
            with self.subTest(draft=draft):
                self.assertFalse(check(policy, draft)["ready"])
                row = {"claim": draft, "verdict": "supported", "evidence": policy, "confidence": 0.99}
                with patch("grounded.jev.verify", return_value=([row], {})):
                    self.assertFalse(check(policy, draft, engine="jev")["ready"])

    def test_scope_is_local_to_the_governing_clause(self):
        for policy, draft in [
            (
                "Return parcels to the main office by 6 pm.",
                "Bring parcels back to the main office by 6 p.m.",
            ),
            ("Staff may claim up to $20.", "Staff can claim an amount capped at $20."),
            ("A 1-year plan covers defects, but excludes theft.", "Theft is excluded."),
        ]:
            with self.subTest(draft=draft):
                row = {"claim": draft, "verdict": "supported", "evidence": policy, "confidence": 0.88}
                with patch("grounded.jev.verify", return_value=([row], {})):
                    self.assertTrue(check(policy, draft, engine="jev")["ready"])

    def test_amount_between_verb_and_payee(self):
        policy = "A retailer pays $30 to a courier."
        self.assertFalse(check(policy, "A courier pays $30 to a retailer.")["ready"])
        self.assertTrue(check(policy, "The courier is paid $30 by the retailer.")["ready"])

    def test_permission_is_attached_to_action_even_when_subject_changes_form(self):
        for policy, draft in [
            ("The applicant may provide identification.", "Identification is mandatory."),
            ("Customers may request a refund.", "A refund is guaranteed."),
            ("Users are allowed to cancel.", "You must cancel."),
        ]:
            with self.subTest(policy=policy):
                row = {"claim": draft, "verdict": "supported", "evidence": policy, "confidence": 1}
                with patch("grounded.jev.verify", return_value=([row], {})):
                    self.assertFalse(check(policy, draft, engine="jev")["ready"])
                self.assertFalse(check(policy, draft)["ready"])
