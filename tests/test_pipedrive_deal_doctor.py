import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pipedrive_deal_doctor as doctor

AS_OF = datetime(2026, 12, 20)
ROOT = os.path.join(os.path.dirname(__file__), "..")

HEADER = ["Deal ID", "Title", "Value", "Currency", "Status",
          "Pipeline", "Stage", "Owner", "Organization",
          "Person", "Expected Close Date", "Add Time",
          "Won Time", "Lost Time", "Lost Reason",
          "Probability", "Last Activity Date",
          "Next Activity Date", "Stage Change Time"]

BASE = {
    "Deal ID": "1", "Title": "Acme renewal", "Value": "5000",
    "Currency": "USD", "Status": "Open", "Pipeline": "Sales",
    "Stage": "Qualified", "Owner": "Ana Ruiz",
    "Organization": "Acme Ltd", "Person": "Maya Chen",
    "Expected Close Date": "2027-01-20",
    "Add Time": "2026-12-10 09:00", "Won Time": "",
    "Lost Time": "", "Lost Reason": "", "Probability": "20",
    "Last Activity Date": "2026-12-18",
    "Next Activity Date": "2026-12-22",
    "Stage Change Time": "2026-12-10",
}


def make_csv(rows, header=HEADER):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=header,
                            extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        merged = dict(BASE)
        merged.update(row)
        writer.writerow({k: merged.get(k, "") for k in header})
    return buffer.getvalue()


def audit(rows, header=HEADER, **opts):
    deals, parse_findings, present, _ = doctor.parse_csv_text(
        make_csv(rows, header), AS_OF)
    merged = doctor.default_opts()
    merged.update(opts)
    findings = parse_findings + doctor.audit(
        deals, present, AS_OF, merged)
    return deals, findings, present


def codes(rows, header=HEADER, **opts):
    return [f.code for f in audit(rows, header, **opts)[1]]


def run_cli(*args, stdin=None):
    return subprocess.run(
        [sys.executable,
         os.path.join(ROOT, "pipedrive_deal_doctor.py")] + list(args),
        capture_output=True, text=True, input=stdin)


class ParsingTests(unittest.TestCase):
    def test_iso_date(self):
        self.assertEqual(doctor.parse_timestamp("2026-12-20"),
                         datetime(2026, 12, 20))

    def test_iso_timestamp(self):
        self.assertEqual(
            doctor.parse_timestamp("2026-12-20 09:30:15"),
            datetime(2026, 12, 20, 9, 30, 15))

    def test_iso_t_and_z(self):
        self.assertEqual(
            doctor.parse_timestamp("2026-12-20T09:30:00Z"),
            datetime(2026, 12, 20, 9, 30))

    def test_iso_offset_dropped(self):
        self.assertEqual(
            doctor.parse_timestamp("2026-12-20 09:30+02:00"),
            datetime(2026, 12, 20, 9, 30))

    def test_us_date(self):
        self.assertEqual(doctor.parse_timestamp("12/20/2026"),
                         datetime(2026, 12, 20))

    def test_day_month_name(self):
        self.assertEqual(doctor.parse_timestamp("20 Dec 2026"),
                         datetime(2026, 12, 20))

    def test_month_day_name(self):
        self.assertEqual(doctor.parse_timestamp("Dec 20 2026"),
                         datetime(2026, 12, 20))

    def test_bad_date_none(self):
        self.assertIsNone(doctor.parse_timestamp("next Friday"))

    def test_empty_date_none(self):
        self.assertIsNone(doctor.parse_timestamp("  "))

    def test_value_plain(self):
        self.assertEqual(doctor.parse_value("5000"), 5000.0)

    def test_value_commas(self):
        self.assertEqual(doctor.parse_value("12,500.50"), 12500.50)

    def test_value_currency_symbol(self):
        self.assertEqual(doctor.parse_value("$5,000"), 5000.0)

    def test_value_currency_code(self):
        self.assertEqual(doctor.parse_value("USD 5000"), 5000.0)

    def test_value_k_shorthand(self):
        self.assertEqual(doctor.parse_value("5k"), 5000.0)

    def test_value_m_shorthand(self):
        self.assertEqual(doctor.parse_value("1.5m"), 1500000.0)

    def test_value_negative(self):
        self.assertEqual(doctor.parse_value("-500"), -500.0)

    def test_value_bad_none(self):
        self.assertIsNone(doctor.parse_value("lots"))

    def test_value_empty_none(self):
        self.assertIsNone(doctor.parse_value(""))

    def test_probability_plain(self):
        self.assertEqual(doctor.parse_probability("80"), 80.0)

    def test_probability_percent(self):
        self.assertEqual(doctor.parse_probability("80%"), 80.0)

    def test_probability_fraction(self):
        self.assertEqual(doctor.parse_probability("0.8"), 80.0)

    def test_probability_bare_one_is_one_percent(self):
        self.assertEqual(doctor.parse_probability("1"), 1.0)

    def test_probability_bad_none(self):
        self.assertIsNone(doctor.parse_probability("high"))

    def test_status_open(self):
        self.assertEqual(doctor.normalize_status("Open"), "open")

    def test_status_closed_won(self):
        self.assertEqual(doctor.normalize_status("Closed Won"),
                         "won")

    def test_status_closed_lost(self):
        self.assertEqual(doctor.normalize_status("closed lost"),
                         "lost")

    def test_status_unknown(self):
        self.assertEqual(doctor.normalize_status("Pending"), "")

    def test_header_normalization(self):
        self.assertEqual(doctor.normalize_header("Deal_ID"),
                         "deal id")
        self.assertEqual(
            doctor.normalize_header("Expected-Close (Date)"),
            "expected close date")

    def test_stage_late(self):
        self.assertEqual(doctor.stage_kind("Proposal Made"),
                         "late")
        self.assertEqual(
            doctor.stage_kind("Negotiations Started"), "late")

    def test_stage_early(self):
        self.assertEqual(doctor.stage_kind("Lead In"), "early")
        self.assertEqual(doctor.stage_kind("Qualified"), "early")

    def test_stage_unknown(self):
        self.assertEqual(doctor.stage_kind("Evaluation"), "")

    def test_titles_exact(self):
        self.assertTrue(doctor.titles_similar("Acme renewal",
                                              "acme  renewal"))

    def test_titles_near(self):
        self.assertTrue(doctor.titles_similar(
            "Acme Ltd annual renewal",
            "Acme Ltd annual renewal deal"))

    def test_titles_different(self):
        self.assertFalse(doctor.titles_similar("Acme renewal",
                                               "Acme expansion"))

    def test_format_money(self):
        self.assertEqual(doctor.format_money(12500, "USD"),
                         "USD 12,500")


class CsvReadingTests(unittest.TestCase):
    def test_base_row_clean(self):
        self.assertEqual(codes([{}]), [])

    def test_alias_headers(self):
        header = ["id", "deal_name", "amount", "deal_status",
                  "deal_owner", "company", "close_date"]
        rows = [{"id": "9", "deal_name": "Alias deal",
                 "amount": "100", "deal_status": "Open",
                 "deal_owner": "Ana", "company": "Acme",
                 "close_date": "2027-01-01"}]
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)
        deals, _, present, _ = doctor.parse_csv_text(
            buffer.getvalue(), AS_OF)
        self.assertEqual(deals[0].deal_id, "9")
        self.assertEqual(deals[0].title, "Alias deal")
        self.assertEqual(deals[0].value, 100.0)
        self.assertIn("expected_close", present)

    def test_no_id_or_title_rejected(self):
        with self.assertRaises(doctor.InputError):
            doctor.parse_csv_text("Foo,Bar\n1,2\n", AS_OF)

    def test_empty_file_rejected(self):
        with self.assertRaises(doctor.InputError):
            doctor.parse_csv_text("", AS_OF)

    def test_title_only_file_ok(self):
        deals, _, _, _ = doctor.parse_csv_text(
            "Title,Status\nSolo deal,Open\n", AS_OF)
        self.assertEqual(len(deals), 1)

    def test_malformed_row_skipped_and_flagged(self):
        text = make_csv([{}]) + "2,Broken,only\n"
        deals, findings, present, rows = \
            doctor.parse_csv_text(text, AS_OF)
        self.assertEqual(len(deals), 1)
        self.assertEqual(rows, 2)
        self.assertEqual([f.code for f in findings],
                         ["malformed-row"])

    def test_blank_lines_ignored(self):
        deals, _, _, rows = doctor.parse_csv_text(
            make_csv([{}]) + "\n\n", AS_OF)
        self.assertEqual((len(deals), rows), (1, 1))

    def test_absent_optional_columns_switch_checks_off(self):
        header = ["Deal ID", "Title", "Status"]
        self.assertEqual(
            codes([{"Deal ID": "1", "Title": "X",
                    "Status": "Open"}], header), [])

    def test_bom_header(self):
        deals, _, _, _ = doctor.parse_csv_text(
            "\ufeff" + make_csv([{}]), AS_OF)
        self.assertEqual(deals[0].deal_id, "1")


class ForecastHygieneTests(unittest.TestCase):
    def test_missing_expected_close(self):
        self.assertIn("missing-expected-close-date",
                      codes([{"Expected Close Date": ""}]))

    def test_missing_expected_close_is_warning(self):
        findings = audit([{"Expected Close Date": ""}])[1]
        self.assertEqual(findings[0].severity, "warning")

    def test_overdue_close_warning(self):
        self.assertIn("overdue-close-date",
                      codes([{"Expected Close Date":
                              "2026-12-10"}]))

    def test_close_long_past_error(self):
        result = audit([{"Expected Close Date": "2026-10-01",
                         "Add Time": "2026-09-01 09:00"}])[1]
        match = [f for f in result
                 if f.code == "close-date-long-past"]
        self.assertEqual(len(match), 1)
        self.assertEqual(match[0].severity, "error")

    def test_close_exactly_overdue_limit_is_warning(self):
        result = codes([{"Expected Close Date": "2026-11-20",
                         "Add Time": "2026-11-01 09:00"}])
        self.assertIn("overdue-close-date", result)
        self.assertNotIn("close-date-long-past", result)

    def test_close_today_not_overdue(self):
        self.assertNotIn("overdue-close-date",
                         codes([{"Expected Close Date":
                                 "2026-12-20"}]))

    def test_overdue_days_flag(self):
        result = codes([{"Expected Close Date": "2026-12-10"}],
                       overdue_days=5)
        self.assertIn("close-date-long-past", result)

    def test_won_deal_no_close_date_needed(self):
        result = codes([{"Status": "Won", "Probability": "100",
                         "Expected Close Date": "",
                         "Won Time": "2026-12-15 10:00",
                         "Next Activity Date": ""}])
        self.assertNotIn("missing-expected-close-date", result)

    def test_rotting_deal(self):
        self.assertIn("rotting-deal", codes([{
            "Add Time": "2026-10-01 09:00",
            "Last Activity Date": "2026-10-20",
            "Next Activity Date": "",
            "Stage Change Time": "2026-10-01"}]))

    def test_rotting_suppresses_no_next_activity(self):
        result = codes([{"Add Time": "2026-10-01 09:00",
                         "Last Activity Date": "2026-10-20",
                         "Next Activity Date": ""}])
        self.assertNotIn("no-next-activity", result)

    def test_recent_activity_not_rotting(self):
        self.assertNotIn("rotting-deal",
                         codes([{"Next Activity Date": ""}]))

    def test_future_next_activity_saves_rotting(self):
        result = codes([{"Add Time": "2026-10-01 09:00",
                         "Last Activity Date": "2026-10-20",
                         "Next Activity Date": "2026-12-22"}])
        self.assertNotIn("rotting-deal", result)

    def test_exactly_stale_limit_not_rotting(self):
        result = codes([{"Last Activity Date": "2026-12-06",
                         "Next Activity Date": ""}])
        self.assertNotIn("rotting-deal", result)

    def test_stale_days_flag(self):
        result = codes([{"Last Activity Date": "2026-12-10",
                         "Next Activity Date": ""}],
                       stale_days=5)
        self.assertIn("rotting-deal", result)

    def test_stale_days_zero_switches_rotting_off(self):
        result = codes([{"Add Time": "2026-10-01 09:00",
                         "Last Activity Date": "2026-10-20",
                         "Next Activity Date": ""}],
                       stale_days=0)
        self.assertNotIn("rotting-deal", result)

    def test_no_next_activity(self):
        self.assertIn("no-next-activity",
                      codes([{"Next Activity Date": ""}]))

    def test_overdue_next_activity(self):
        self.assertIn("overdue-next-activity",
                      codes([{"Next Activity Date":
                              "2026-12-15"}]))

    def test_missing_add_time(self):
        self.assertIn("missing-add-time",
                      codes([{"Add Time": ""}]))


class ValueAndProbabilityTests(unittest.TestCase):
    def test_zero_value_late_stage_error(self):
        result = audit([{"Value": "0",
                         "Stage": "Negotiations Started",
                         "Probability": "80"}])[1]
        match = [f for f in result
                 if f.code == "zero-value-late-stage"]
        self.assertEqual(match[0].severity, "error")

    def test_missing_value_late_stage_error(self):
        self.assertIn("zero-value-late-stage",
                      codes([{"Value": "",
                              "Stage": "Proposal Made",
                              "Probability": "60"}]))

    def test_zero_value_early_warning(self):
        self.assertIn("zero-value", codes([{"Value": "0"}]))

    def test_missing_value_early_warning(self):
        self.assertIn("missing-value", codes([{"Value": ""}]))

    def test_invalid_value(self):
        self.assertIn("invalid-value", codes([{"Value": "lots"}]))

    def test_negative_value(self):
        self.assertIn("invalid-value", codes([{"Value": "-5"}]))

    def test_won_zero_value_warning(self):
        self.assertIn("won-zero-value", codes([{
            "Status": "Won", "Value": "0",
            "Probability": "100",
            "Won Time": "2026-12-15 10:00",
            "Next Activity Date": ""}]))

    def test_missing_currency(self):
        self.assertIn("missing-currency",
                      codes([{"Currency": ""}]))

    def test_probability_over_100(self):
        self.assertIn("invalid-probability",
                      codes([{"Probability": "140"}]))

    def test_probability_negative(self):
        self.assertIn("invalid-probability",
                      codes([{"Probability": "-5"}]))

    def test_probability_unreadable(self):
        self.assertIn("invalid-probability",
                      codes([{"Probability": "high"}]))

    def test_open_at_100_error(self):
        result = audit([{"Probability": "100"}])[1]
        match = [f for f in result if f.code ==
                 "probability-status-contradiction"]
        self.assertEqual(match[0].severity, "error")

    def test_won_at_zero_error(self):
        self.assertIn("probability-status-contradiction",
                      codes([{"Status": "Won",
                              "Probability": "0",
                              "Won Time": "2026-12-15 10:00",
                              "Next Activity Date": ""}]))

    def test_lost_at_100_error(self):
        self.assertIn("probability-status-contradiction",
                      codes([{"Status": "Lost",
                              "Probability": "100",
                              "Lost Time": "2026-12-15 10:00",
                              "Lost Reason": "Budget",
                              "Next Activity Date": ""}]))

    def test_won_below_100_warning(self):
        result = audit([{"Status": "Won", "Probability": "80",
                         "Won Time": "2026-12-15 10:00",
                         "Next Activity Date": ""}])[1]
        match = [f for f in result if f.code ==
                 "probability-status-contradiction"]
        self.assertEqual(match[0].severity, "warning")

    def test_lost_above_zero_warning(self):
        self.assertIn("probability-status-contradiction",
                      codes([{"Status": "Lost",
                              "Probability": "20",
                              "Lost Time": "2026-12-15 10:00",
                              "Lost Reason": "Budget",
                              "Next Activity Date": ""}]))

    def test_early_stage_high_probability(self):
        self.assertIn("probability-stage-mismatch",
                      codes([{"Stage": "Lead In",
                              "Probability": "90"}]))

    def test_late_stage_low_probability(self):
        self.assertIn("probability-stage-mismatch",
                      codes([{"Stage": "Proposal Made",
                              "Probability": "10"}]))

    def test_open_zero_probability(self):
        self.assertIn("probability-stage-mismatch",
                      codes([{"Probability": "0"}]))

    def test_aligned_probability_quiet(self):
        self.assertEqual(codes([{"Stage": "Proposal Made",
                                 "Probability": "60"}]), [])

    def test_fraction_probability_read(self):
        self.assertEqual(codes([{"Probability": "0.2"}]), [])


class StatusAndDateTests(unittest.TestCase):
    def test_missing_status(self):
        self.assertIn("missing-status", codes([{"Status": ""}]))

    def test_invalid_status(self):
        self.assertIn("invalid-status",
                      codes([{"Status": "Pending-ish"}]))

    def test_deleted_deal_warning(self):
        self.assertIn("deleted-deal",
                      codes([{"Status": "Deleted"}]))

    def test_won_no_won_time(self):
        self.assertIn("won-no-won-time", codes([{
            "Status": "Won", "Probability": "100",
            "Next Activity Date": ""}]))

    def test_lost_no_lost_reason(self):
        self.assertIn("lost-no-lost-reason", codes([{
            "Status": "Lost", "Probability": "0",
            "Lost Time": "2026-12-15 10:00",
            "Next Activity Date": ""}]))

    def test_lost_no_lost_time(self):
        self.assertIn("lost-no-lost-time", codes([{
            "Status": "Lost", "Probability": "0",
            "Lost Reason": "Budget",
            "Next Activity Date": ""}]))

    def test_open_with_won_time(self):
        self.assertIn("open-with-close-time",
                      codes([{"Won Time": "2026-12-15 10:00"}]))

    def test_open_with_lost_time(self):
        self.assertIn("open-with-close-time",
                      codes([{"Lost Time": "2026-12-15 10:00"}]))

    def test_won_with_lost_time_contradiction(self):
        self.assertIn("date-contradiction", codes([{
            "Status": "Won", "Probability": "100",
            "Won Time": "2026-12-15 10:00",
            "Lost Time": "2026-12-16 10:00",
            "Next Activity Date": ""}]))

    def test_closed_before_created(self):
        self.assertIn("date-contradiction", codes([{
            "Status": "Won", "Probability": "100",
            "Won Time": "2026-12-05 10:00",
            "Next Activity Date": ""}]))

    def test_created_after_expected_close(self):
        self.assertIn("date-contradiction", codes([{
            "Expected Close Date": "2026-12-01"}]))

    def test_expected_close_same_day_as_created_ok(self):
        result = codes([{"Expected Close Date": "2026-12-10"}])
        self.assertNotIn("date-contradiction", result)

    def test_last_activity_before_created(self):
        self.assertIn("date-contradiction", codes([{
            "Last Activity Date": "2026-12-01"}]))

    def test_future_add_time(self):
        self.assertIn("future-timestamp", codes([{
            "Add Time": "2027-01-05 09:00",
            "Expected Close Date": "2027-02-01",
            "Stage Change Time": "2026-12-10"}]))

    def test_future_expected_close_is_a_plan(self):
        self.assertNotIn("future-timestamp", codes([{}]))

    def test_future_next_activity_is_a_plan(self):
        self.assertNotIn("future-timestamp", codes([{}]))

    def test_future_won_time(self):
        self.assertIn("future-timestamp", codes([{
            "Status": "Won", "Probability": "100",
            "Won Time": "2027-01-05 10:00",
            "Next Activity Date": ""}]))

    def test_invalid_timestamp(self):
        self.assertIn("invalid-timestamp", codes([{
            "Expected Close Date": "next Friday-ish"}]))

    def test_high_value_same_day_won(self):
        self.assertIn("high-value-same-day-won", codes([{
            "Status": "Won", "Value": "50000",
            "Probability": "100",
            "Add Time": "2026-12-15 09:00",
            "Won Time": "2026-12-15 16:00",
            "Last Activity Date": "2026-12-15",
            "Stage Change Time": "2026-12-15",
            "Expected Close Date": "2026-12-15",
            "Next Activity Date": ""}]))

    def test_small_same_day_won_quiet(self):
        self.assertNotIn("high-value-same-day-won", codes([{
            "Status": "Won", "Value": "500",
            "Probability": "100",
            "Add Time": "2026-12-15 09:00",
            "Won Time": "2026-12-15 16:00",
            "Last Activity Date": "2026-12-15",
            "Stage Change Time": "2026-12-15",
            "Expected Close Date": "2026-12-15",
            "Next Activity Date": ""}]))

    def test_high_value_flag(self):
        result = codes([{
            "Status": "Won", "Value": "500",
            "Probability": "100",
            "Add Time": "2026-12-15 09:00",
            "Won Time": "2026-12-15 16:00",
            "Last Activity Date": "2026-12-15",
            "Stage Change Time": "2026-12-15",
            "Expected Close Date": "2026-12-15",
            "Next Activity Date": ""}], high_value=100)
        self.assertIn("high-value-same-day-won", result)


class OwnershipAndDuplicateTests(unittest.TestCase):
    def test_missing_owner_open_error(self):
        result = audit([{"Owner": ""}])[1]
        match = [f for f in result
                 if f.code == "missing-owner"]
        self.assertEqual(match[0].severity, "error")

    def test_closed_no_owner_warning(self):
        self.assertIn("closed-no-owner", codes([{
            "Status": "Won", "Owner": "",
            "Probability": "100",
            "Won Time": "2026-12-15 10:00",
            "Next Activity Date": ""}]))

    def test_no_person_no_organization(self):
        self.assertIn("no-person-no-organization",
                      codes([{"Organization": "",
                              "Person": ""}]))

    def test_person_only_ok(self):
        self.assertEqual(codes([{"Organization": ""}]), [])

    def test_organization_only_ok(self):
        self.assertEqual(codes([{"Person": ""}]), [])

    def test_missing_title(self):
        self.assertIn("missing-title", codes([{"Title": ""}]))

    def test_missing_stage(self):
        self.assertIn("missing-stage", codes([{"Stage": "",
                                               "Probability":
                                               "30"}]))

    def test_missing_pipeline(self):
        self.assertIn("missing-pipeline",
                      codes([{"Pipeline": ""}]))

    def test_empty_deal_id(self):
        self.assertIn("empty-deal-id", codes([{"Deal ID": ""}]))

    def test_duplicate_deal_id(self):
        self.assertIn("duplicate-deal-id",
                      codes([{}, {"Title": "Other deal",
                                  "Organization": "Other Co"}]))

    def test_duplicate_deal_same_org_similar_title(self):
        rows = [{"Title": "Acme Ltd annual renewal"},
                {"Deal ID": "2",
                 "Title": "Acme Ltd annual renewal deal"}]
        self.assertIn("duplicate-deal", codes(rows))

    def test_same_title_different_org_not_duplicate(self):
        rows = [{}, {"Deal ID": "2",
                     "Organization": "Other Co",
                     "Person": "Other Person"}]
        self.assertNotIn("duplicate-deal", codes(rows))

    def test_duplicate_person_fallback(self):
        rows = [{"Organization": ""},
                {"Deal ID": "2", "Organization": ""}]
        self.assertIn("duplicate-deal", codes(rows))

    def test_closed_original_not_duplicate(self):
        rows = [{"Status": "Won", "Probability": "100",
                 "Won Time": "2026-12-15 10:00",
                 "Next Activity Date": ""},
                {"Deal ID": "2"}]
        self.assertNotIn("duplicate-deal", codes(rows))

    def test_duplicate_outside_window_quiet(self):
        rows = [{"Add Time": "2026-01-10 09:00",
                 "Last Activity Date": "2026-12-18",
                 "Stage Change Time": "2026-01-10",
                 "Expected Close Date": "2027-01-20"},
                {"Deal ID": "2"}]
        self.assertNotIn("duplicate-deal", codes(rows))

    def test_dup_days_zero_no_window(self):
        rows = [{"Add Time": "2026-01-10 09:00",
                 "Stage Change Time": "2026-01-10"},
                {"Deal ID": "2"}]
        self.assertIn("duplicate-deal", codes(rows, dup_days=0))

    def test_mixed_currency_minority_flagged(self):
        rows = [{}, {"Deal ID": "2", "Title": "Beta deal",
                     "Organization": "Beta Co"},
                {"Deal ID": "3", "Title": "Euro deal",
                 "Organization": "Euro Co",
                 "Currency": "EUR"}]
        findings = audit(rows)[1]
        match = [f for f in findings
                 if f.code == "mixed-currency-pipeline"]
        self.assertEqual(len(match), 1)
        self.assertEqual(match[0].deal_id, "3")

    def test_mixed_currency_across_pipelines_ok(self):
        rows = [{}, {"Deal ID": "2", "Title": "Euro deal",
                     "Organization": "Euro Co",
                     "Pipeline": "Partners",
                     "Currency": "EUR"}]
        self.assertNotIn("mixed-currency-pipeline", codes(rows))

    def test_closed_deals_not_in_mixed_currency(self):
        rows = [{}, {"Deal ID": "2", "Title": "Old euro deal",
                     "Organization": "Euro Co",
                     "Currency": "EUR", "Status": "Won",
                     "Probability": "100",
                     "Won Time": "2026-12-15 10:00",
                     "Next Activity Date": ""}]
        self.assertNotIn("mixed-currency-pipeline", codes(rows))


class SummaryTests(unittest.TestCase):
    def summary(self, rows, **opts):
        deals, findings, present = audit(rows, **opts)
        return doctor.summarize(deals, findings, present, AS_OF)

    def test_health_clean_100(self):
        self.assertEqual(self.summary([{}])["health"], 100)

    def test_health_formula(self):
        # 2 deals, 1 error: 100 - 100//2 = 50
        result = self.summary([{"Owner": ""},
                               {"Deal ID": "2",
                                "Title": "Beta deal",
                                "Organization": "Beta Co"}])
        self.assertEqual(result["health"], 50)

    def test_health_floor_zero(self):
        result = self.summary([{"Owner": "",
                                "Status": "Bogus"}])
        self.assertEqual(result["health"], 0)

    def test_status_counts(self):
        result = self.summary([{},
                               {"Deal ID": "2", "Status": "Won",
                                "Probability": "100",
                                "Won Time": "2026-12-15 10:00",
                                "Title": "Won deal",
                                "Organization": "Won Co",
                                "Next Activity Date": ""}])
        self.assertEqual((result["open"], result["won"]),
                         (1, 1))

    def test_open_value_by_currency_not_mixed(self):
        result = self.summary([{},
                               {"Deal ID": "2", "Title": "Euro",
                                "Organization": "Euro Co",
                                "Pipeline": "Partners",
                                "Currency": "EUR",
                                "Value": "7000"}])
        self.assertEqual(result["open_value_by_currency"],
                         {"EUR": 7000.0, "USD": 5000.0})

    def test_weighted_pipeline(self):
        result = self.summary([{"Value": "10000",
                                "Probability": "20"}])
        self.assertEqual(
            result["weighted_pipeline_by_currency"],
            {"USD": 2000.0})

    def test_stage_value(self):
        result = self.summary([{}])
        entry = result["stage_value"]["Qualified"]
        self.assertEqual(entry["deals"], 1)
        self.assertEqual(entry["value_by_currency"],
                         {"USD": 5000.0})

    def test_forecast_hygiene_shares(self):
        result = self.summary([{},
                               {"Deal ID": "2", "Title": "Beta",
                                "Organization": "Beta Co",
                                "Expected Close Date": "",
                                "Next Activity Date": ""}])
        self.assertEqual(
            result["forecast_hygiene"]
            ["expected_close_share"], 50.0)
        self.assertEqual(
            result["forecast_hygiene"]
            ["next_activity_share"], 50.0)

    def test_win_rate(self):
        rows = [{"Status": "Won", "Probability": "100",
                 "Won Time": "2026-12-15 10:00",
                 "Next Activity Date": ""},
                {"Deal ID": "2", "Status": "Lost",
                 "Probability": "0", "Title": "Lost deal",
                 "Organization": "Lost Co",
                 "Lost Time": "2026-12-15 10:00",
                 "Lost Reason": "Budget",
                 "Next Activity Date": ""}]
        self.assertEqual(self.summary(rows)["win_rate"], 50.0)

    def test_rotting_count(self):
        result = self.summary([{
            "Add Time": "2026-10-01 09:00",
            "Last Activity Date": "2026-10-20",
            "Next Activity Date": ""}])
        self.assertEqual(result["rotting"], 1)

    def test_risk_levels(self):
        self.assertEqual(doctor.risk_level(20), "HIGH")
        self.assertEqual(doctor.risk_level(6), "MEDIUM")
        self.assertEqual(doctor.risk_level(3), "LOW")

    def test_deal_rows_riskiest_first(self):
        result = self.summary([{},
                               {"Deal ID": "2", "Owner": "",
                                "Title": "Beta deal",
                                "Organization": "Beta Co"}])
        self.assertEqual(result["deal_rows"][0]["deal_id"], "2")

    def test_owner_table(self):
        result = self.summary([{}])
        self.assertEqual(result["owners"][0]["owner"],
                         "Ana Ruiz")
        self.assertEqual(result["owners"][0]["open"], 1)

    def test_findings_by_code(self):
        result = self.summary([{"Owner": ""}])
        self.assertEqual(
            result["findings_by_code"]["missing-owner"], 1)


class DiffTests(unittest.TestCase):
    def compare(self, old, new, *args):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "old.csv")
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write(old)
            return run_cli("-", "--diff", path, "--as-of", "2026-12-20",
                           *args, stdin=new)

    def test_added_removed_changed_and_unchanged(self):
        old = make_csv([{}, {"Deal ID": "2"}, {"Deal ID": "3"}])
        new = make_csv([{"Deal ID": "3", "Title": "Renamed"},
                        {"Stage": "Proposal", "Value": "6000"},
                        {"Deal ID": "4"}])
        result = self.compare(old, new, "--json")
        diff = json.loads(result.stdout)["diff"]
        self.assertEqual(diff["added"], ["4"])
        self.assertEqual(diff["removed"], ["2"])
        self.assertEqual(diff["changed"], {"1": {
            "stage": {"old": "Qualified", "new": "Proposal"},
            "value": {"old": "5000", "new": "6000"},
        }})

    def test_text_changes_and_equivalent_values(self):
        old = make_csv([{}])
        new = make_csv([{"Status": "Won", "Value": "5,000.00",
                         "Probability": "100%", "Expected Close Date": ""}])
        text = self.compare(old, new).stdout
        self.assertIn('status: "Open" -> "Won"', text)
        self.assertIn('probability: "20" -> "100%"', text)
        self.assertIn('expected_close: "2027-01-20" -> ""', text)
        self.assertNotIn('value: "5000"', text)

    def test_samples_keep_current_audit_and_exit_code(self):
        new = os.path.join(ROOT, "samples", "sample.csv")
        old = os.path.join(ROOT, "samples", "clean.csv")
        args = (new, "--as-of", "2026-12-20", "--json")
        result = run_cli(*args, "--diff", old)
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        diff = report.pop("diff")
        self.assertEqual(report, json.loads(run_cli(*args).stdout))
        self.assertIn("1", diff["removed"])
        self.assertEqual(diff["added"].count("201"), 1)
        self.assertEqual(diff["skipped_rows"], {"old": 0, "new": 1})

    def test_ambiguous_ids_are_not_paired(self):
        old = make_csv([{}, {"Stage": "Proposal"}, {"Deal ID": ""}])
        diff = json.loads(self.compare(old, make_csv([{}]), "--json").stdout)["diff"]
        self.assertEqual(diff["changed"], {})
        self.assertEqual(diff["removed"], [])
        self.assertEqual(diff["duplicate_ids"], ["1"])
        self.assertEqual(diff["skipped_rows"], {"old": 1, "new": 0})

    def test_missing_id_column_or_two_stdin_inputs(self):
        result = self.compare("Title\nTest\n", make_csv([{}]))
        self.assertEqual(result.returncode, 2)
        self.assertIn("Deal ID", result.stderr)
        self.assertEqual(run_cli("-", "--diff", "-", stdin=make_csv([{}])).returncode, 2)

    def test_compare_only_shared_columns(self):
        old = make_csv([{}], header=["Deal ID", "Stage"])
        result = self.compare(old, make_csv([{}]), "--json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["diff"]["changed"], {})

    def test_csv_findings_remain_machine_readable(self):
        new = make_csv([{"Deal ID": "2"}])
        result = self.compare(make_csv([{}]), new, "--format", "csv")
        self.assertEqual(result.stdout, doctor.render_csv([]).strip() + "\n")
        self.assertIn("Added: 2", result.stderr)
        self.assertIn("Removed: 1", result.stderr)


class RenderAndCliTests(unittest.TestCase):
    def sample(self, name):
        return os.path.join(ROOT, "samples", name)

    def test_clean_sample(self):
        result = run_cli(self.sample("clean.csv"),
                         "--as-of", "2026-12-20")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Health score: 100/100", result.stdout)
        self.assertIn("Errors: 0  Warnings: 0", result.stdout)

    def test_warnings_sample_exit_zero(self):
        result = run_cli(self.sample("warnings-only.csv"),
                         "--as-of", "2026-12-20")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Errors: 0  Warnings: 11", result.stdout)
        self.assertIn("Health score: 80/100", result.stdout)

    def test_warnings_sample_strict_exit_one(self):
        result = run_cli(self.sample("warnings-only.csv"),
                         "--as-of", "2026-12-20", "--strict")
        self.assertEqual(result.returncode, 1)

    def test_messy_sample(self):
        result = run_cli(self.sample("sample.csv"),
                         "--as-of", "2026-12-20")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Deals: 31", result.stdout)
        self.assertIn("Errors: 20  Warnings: 13", result.stdout)
        self.assertIn("Health score: 28/100", result.stdout)

    def test_json_output(self):
        result = run_cli(self.sample("sample.csv"),
                         "--as-of", "2026-12-20", "--json")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["tool"],
                         "pipedrive-deal-doctor")
        self.assertEqual(payload["summary"]["deals"], 31)
        self.assertEqual(len(payload["findings"]), 33)

    def test_csv_format(self):
        result = run_cli(self.sample("warnings-only.csv"),
                         "--as-of", "2026-12-20",
                         "--format", "csv")
        lines = result.stdout.strip().splitlines()
        self.assertEqual(lines[0],
                         "severity,code,deal_id,title,row,"
                         "message")
        self.assertEqual(len(lines), 12)

    def test_check_flag(self):
        result = run_cli(self.sample("sample.csv"),
                         "--as-of", "2026-12-20", "--check")
        self.assertEqual(result.returncode, 1)
        clean = run_cli(self.sample("clean.csv"),
                        "--as-of", "2026-12-20", "--check")
        self.assertEqual(clean.returncode, 0)

    def test_fail_on_never(self):
        result = run_cli(self.sample("sample.csv"),
                         "--as-of", "2026-12-20",
                         "--fail-on", "never")
        self.assertEqual(result.returncode, 0)

    def test_fail_on_warning(self):
        result = run_cli(self.sample("warnings-only.csv"),
                         "--as-of", "2026-12-20",
                         "--fail-on", "warning")
        self.assertEqual(result.returncode, 1)

    def test_missing_file_exit_two(self):
        result = run_cli("no-such-file.csv")
        self.assertEqual(result.returncode, 2)

    def test_not_a_deals_export_exit_two(self):
        result = run_cli("-", stdin="Foo,Bar\n1,2\n")
        self.assertEqual(result.returncode, 2)

    def test_stdin(self):
        with open(self.sample("clean.csv")) as handle:
            text = handle.read()
        result = run_cli("-", "--as-of", "2026-12-20",
                         stdin=text)
        self.assertEqual(result.returncode, 0)

    def test_version(self):
        result = run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("1.0.0", result.stdout)

    def test_bad_as_of_exit_two(self):
        result = run_cli(self.sample("clean.csv"),
                         "--as-of", "not-a-date")
        self.assertEqual(result.returncode, 2)

    def test_verbose_shows_all(self):
        result = run_cli(self.sample("sample.csv"),
                         "--as-of", "2026-12-20", "--verbose")
        self.assertNotIn("use --verbose", result.stdout)

    def test_max_examples_truncates(self):
        result = run_cli(self.sample("sample.csv"),
                         "--as-of", "2026-12-20",
                         "--max-examples", "1")
        self.assertIn("use --verbose", result.stdout)

    def test_out_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "report.txt")
            result = run_cli(self.sample("clean.csv"),
                             "--as-of", "2026-12-20",
                             "--out", target)
            self.assertEqual(result.returncode, 0)
            with open(target) as handle:
                self.assertIn("Health score: 100/100",
                              handle.read())

    def test_text_report_sections(self):
        result = run_cli(self.sample("sample.csv"),
                         "--as-of", "2026-12-20")
        for section in ("Open pipeline value by stage:",
                        "Open deals per owner:",
                        "Per-deal health table",
                        "Findings by code:",
                        "Forecast hygiene:",
                        "Rotting deals:"):
            self.assertIn(section, result.stdout)

    def test_no_em_dashes_in_output(self):
        result = run_cli(self.sample("sample.csv"),
                         "--as-of", "2026-12-20", "--verbose")
        self.assertNotIn("\u2014", result.stdout)


if __name__ == "__main__":
    unittest.main()
