import unittest

from grounded.hours import opening_hours


class OpeningHoursTests(unittest.TestCase):
    def test_weekday_schedule_supports_weekday_summary(self):
        self.assertEqual(
            opening_hours(
                "The help desk is open from 8 a.m. to 6 p.m. Monday through Friday.",
                "The help desk is open on weekdays.",
            ),
            "supported",
        )

    def test_weekday_summary_does_not_establish_full_hours(self):
        self.assertEqual(
            opening_hours(
                "The help desk is open on weekdays.",
                "The help desk is open from 8 a.m. to 6 p.m. Monday through Friday.",
            ),
            "unsupported",
        )

    def test_day_subset_with_same_hours_is_supported(self):
        self.assertEqual(
            opening_hours(
                "The museum is open Tuesday through Sunday, 10 a.m. to 5 p.m.",
                "The museum is open Sundays from ten until five.",
            ),
            "supported",
        )

    def test_disjoint_days_are_contradicted_by_complete_schedule(self):
        self.assertEqual(
            opening_hours(
                "The help desk is open from 8 a.m. to 6 p.m. Monday through Friday.",
                "The help desk is open on Saturdays from 8 a.m. to 6 p.m.",
            ),
            "contradicted",
        )

    def test_time_mismatch_on_included_day_is_contradicted(self):
        self.assertEqual(
            opening_hours(
                "The museum is open Tuesday through Sunday, 10 a.m. to 5 p.m.",
                "The museum is open Sundays from 11 a.m. to 5 p.m.",
            ),
            "contradicted",
        )

    def test_broader_day_claim_is_unsupported(self):
        self.assertEqual(
            opening_hours(
                "The museum is open Sundays, 10 a.m. to 5 p.m.",
                "The museum is open weekends from 10 a.m. to 5 p.m.",
            ),
            "unsupported",
        )

    def test_subject_must_match_exactly(self):
        self.assertIsNone(
            opening_hours(
                "The help desk is open from 8 a.m. to 6 p.m. Monday through Friday.",
                "The museum is open on weekdays.",
            )
        )

    def test_extra_constraints_are_not_dropped(self):
        self.assertIsNone(
            opening_hours(
                "The museum is open Tuesday through Sunday, 10 a.m. to 5 p.m. except holidays.",
                "The museum is open Sundays from ten until five.",
            )
        )

    def test_partial_or_unrecognized_schedule_defers(self):
        self.assertIsNone(opening_hours("The museum opens at 10 a.m.", "The museum opens at 10 a.m."))
        self.assertIsNone(
            opening_hours("The museum is usually open Sundays.", "The museum is open Sundays.")
        )


if __name__ == "__main__":
    unittest.main()
