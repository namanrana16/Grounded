import unittest
from unittest.mock import patch

from grounded import check


class CoverageTests(unittest.TestCase):
    def test_paraphrases_are_bidirectional_for_the_checklist(self):
        examples = [
            (
                "Staff must wear ID badges inside the office.",
                "Employees are required to display identification badges in the office.",
            ),
            (
                "Appointments must be booked at least 24 hours in advance.",
                "An appointment needs to be booked at least a day ahead.",
            ),
            (
                "Full-time employees may work remotely with supervisor approval.",
                "With their supervisor's agreement, full-time staff can work from home.",
            ),
            (
                "A laptop must be returned to the IT desk by 6 p.m.",
                "You are required to bring the laptop back to the IT desk no later than 6 p.m.",
            ),
            ("The plan includes 4 seats.", "The plan has four seats."),
        ]
        for reference, draft in examples:
            with self.subTest(answer=draft):
                result = check(reference, draft, [reference])
                self.assertTrue(result["ready"], result)
                self.assertEqual(result["claims"][0]["evidence"], reference)

    def test_condition_preserved_in_compact_wording(self):
        policy = "Returns are accepted within 14 days if the item is unused and the receipt is included."
        draft = "You can return an unused item with its receipt within 14 days."
        self.assertTrue(check(policy, draft, [policy])["ready"])
        for omitted in ("unused ", "with its receipt ", "within 14 days"):
            self.assertFalse(check(policy, draft.replace(omitted, ""))["ready"])

    def test_material_differences_are_not_synonyms(self):
        for policy, draft in [
            ("Staff must wear ID badges.", "Staff must carry ID badges."),
            (
                "Full-time employees may work remotely with supervisor approval.",
                "Full-time staff can work from home.",
            ),
            ("Full-time employees may work remotely.", "Staff may work remotely."),
            (
                "An appointment must be booked at least 24 hours ahead.",
                "An appointment must be booked at least 2 days ahead.",
            ),
            ("Refunds take one business day.", "Refunds take 24 hours."),
            ("The plan has four seats.", "The plan has five seats."),
            ("Returns are accepted by March 1.", "Returns are accepted after March 1."),
            ("The fee is $20.", "The fee is 20%."),
        ]:
            with self.subTest(draft=draft):
                self.assertFalse(check(policy, draft)["ready"])

    @patch("grounded.jev.verify")
    def test_checklist_is_local_after_jev_and_needs_all_parts(self, verify):
        policy = "Staff must wear ID badges. Visitors must sign in."
        draft = "Employees are required to display identification badges."
        verify.return_value = (
            [
                {
                    "claim": draft,
                    "verdict": "supported",
                    "reason": "Matches",
                    "evidence": "Staff must wear ID badges.",
                    "confidence": 0.9,
                }
            ],
            {},
        )
        fact = "Staff must wear ID badges and visitors must sign in."
        report = check(policy, draft, ["Staff must wear ID badges.", fact], engine="jev")
        self.assertEqual(report["missing"], [fact])
        verify.assert_called_once_with(["Staff must wear ID badges.", "Visitors must sign in."], [draft])
        self.assertTrue(check(policy, policy, [fact])["ready"])

    def test_only_supported_parts_cover_a_checklist(self):
        policy = "The team plan includes 8 seats and 200 GB of storage."
        required = ["The team plan has eight seats.", "The team plan has 200 GB of storage."]
        result = check(policy, "The team plan includes 4 seats and 200 GB of storage.", required)
        self.assertEqual(result["missing"], required[:1])
        self.assertEqual([c["verdict"] for c in result["claims"]], ["contradicted", "supported"])
        self.assertTrue(all(c["evidence"] == policy for c in result["claims"]))

    def test_limits_are_directional(self):
        self.assertTrue(
            check("Delivery takes at most 2 days.", "Delivery takes at most 4 days.")["ready"]
        )
        self.assertFalse(
            check("Delivery takes at most 4 days.", "Delivery takes at most 2 days.")["ready"]
        )
        self.assertFalse(check("Returns take at most 2 days.", "Returns take at most 5 days.")["ready"])
        self.assertFalse(
            check("Delivery takes at most 2 days.", "Delivery takes exactly 2 days.")["ready"]
        )

    def test_days_do_not_supply_specific_hours(self):
        policy = "The shop is open from 9 a.m. to 5 p.m. Monday through Friday."
        days = "The shop is open Monday through Friday."
        hours = "The shop is open from 9 a.m. to 5 p.m."
        report = check(policy, "The shop is open on weekdays.", [days, hours])
        self.assertEqual(report["claims"][0]["verdict"], "supported")
        self.assertEqual(report["missing"], [hours])

    def test_a_list_can_support_one_named_language(self):
        policy = "The portal is available in English, Hindi, and French."
        self.assertTrue(check(policy, "Hindi is one of the languages supported by the portal.")["ready"])
        self.assertFalse(
            check(policy, "Italian is one of the languages supported by the portal.")["ready"]
        )
        self.assertFalse(check(policy, "Hindi is the only language supported by the portal.")["ready"])

    def test_coverage_and_exclusions_are_separate(self):
        policy = "The 3-year warranty covers electrical faults, but excludes accidental damage."
        report = check(
            policy, "Electrical faults are covered for three years. Accidental damage is not covered."
        )
        self.assertTrue(report["ready"], report)
        self.assertFalse(check(policy, "Accidental damage is covered.")["ready"])

    def test_ordinary_time_and_quantity_paraphrases(self):
        for reference, draft in [
            ("Processing takes 48 hours.", "Processing takes two days."),
            ("Processing takes 14 days.", "Processing takes two weeks."),
            ("Refunds take 3 to 5 business days.", "Refunds take three to five working days."),
            ("A session lasts 30 minutes.", "A session lasts half an hour."),
            ("Members receive a 25% discount.", "Members get one-quarter off."),
            (
                "Eligible users may arrive up to 5 minutes late, subject to availability.",
                "Eligible users can arrive 5 minutes late if available.",
            ),
        ]:
            with self.subTest(draft=draft):
                self.assertTrue(check(reference, draft)["ready"])

    def test_unchanged_numbers_cannot_hide_a_changed_limit(self):
        for policy, draft in [
            ("A class starts at 9 a.m.", "A class starts at 9 p.m."),
            (
                "Eligible users may arrive up to 5 minutes late, subject to availability.",
                "Eligible users can arrive 5 minutes late.",
            ),
            ("Delivery takes at most 3 business days.", "Delivery takes at most 4 days."),
            ("Staff may claim at most $30.", "Staff may claim at most $50."),
            ("Returns are allowed within 2 weeks.", "Returns are allowed within 15 days."),
            ("Members receive a 20% discount.", "Members get one-quarter off."),
        ]:
            with self.subTest(draft=draft):
                self.assertFalse(check(policy, draft)["ready"])

    def test_returns_and_conditions_remain_attached(self):
        policy = "Unused items can be returned for a refund within 10 calendar days after delivery."
        draft = (
            "A refund is available for an item that has not been used when it is sent back "
            "no later than 10 calendar days from delivery."
        )
        self.assertTrue(check(policy, draft, [policy])["ready"])
        for missing in ("that has not been used ", "calendar ", "from delivery"):
            self.assertFalse(check(policy, draft.replace(missing, ""))["ready"])

    def test_reworded_eligibility_and_deadline(self):
        policy = "Final-sale items are not returnable."
        self.assertTrue(check(policy, "Final-sale purchases cannot be returned.", [policy])["ready"])
        self.assertFalse(check(policy, "Purchases cannot be returned.")["ready"])
        self.assertFalse(check("Staff may cancel.", "Staff need to cancel.")["ready"])

    def test_calendar_and_business_days_are_distinct(self):
        policy = "Allow 3 calendar days."
        self.assertFalse(check(policy, "Allow 3 business days.")["ready"])
        self.assertFalse(check(policy, "Allow 3 days.")["ready"])

    def test_swapped_clock_periods_cannot_fall_back_to_word_overlap(self):
        policy = "The clinic is open Monday 9 am to 5 pm."
        draft = "The clinic is open Monday 9 pm to 5 am."
        self.assertFalse(check(policy, draft)["ready"])
        row = {
            "claim": draft,
            "verdict": "supported",
            "reason": "Match",
            "evidence": policy,
            "confidence": 0.98,
        }
        with patch("grounded.jev.verify", return_value=([row], {})):
            self.assertFalse(check(policy, draft, engine="jev")["ready"])
