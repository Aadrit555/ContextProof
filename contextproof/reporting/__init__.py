"""Reporting package."""

from contextproof.reporting.html_report import write_html_report
from contextproof.reporting.json_report import write_json_report
from contextproof.reporting.junit import write_junit_report

__all__ = ["write_html_report", "write_json_report", "write_junit_report"]
