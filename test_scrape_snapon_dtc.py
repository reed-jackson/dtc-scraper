import tempfile
import unittest
from pathlib import Path

from scrape_snapon_dtc import extract_text_lines, parse_dtc_rows, read_existing_rows, write_rows


HTML_FIXTURE = """
<html>
  <body>
    <section>
      <h2>Diagnostic Trouble Codes - Global and Local P-Codes</h2>
      <div>P0001&nbsp;-&nbsp;Fuel Volume Regulator A Control Circuit/Open</div>
      <div>P000A - A Camshaft Position Slow Response Bank 1</div>
      <div>B-Codes</div>
      <div>B0001 - Driver Frontal Stage 1 Deployment Control</div>
      <div>U0001 - High Speed CAN Communication Bus</div>
    </section>
  </body>
</html>
"""


class ScrapeSnaponDtcTests(unittest.TestCase):
    def test_extracts_dtc_rows_from_html(self) -> None:
        rows = parse_dtc_rows(extract_text_lines(HTML_FIXTURE))
        self.assertEqual(
            rows,
            {
                "P0001": "Fuel Volume Regulator A Control Circuit/Open",
                "P000A": "A Camshaft Position Slow Response Bank 1",
                "B0001": "Driver Frontal Stage 1 Deployment Control",
                "U0001": "High Speed CAN Communication Bus",
            },
        )

    def test_writes_and_reads_csv_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "dtc.csv"
            write_rows(path, {"P0001": "First value", "B0001": "Second value"})
            self.assertEqual(
                read_existing_rows(path),
                {"B0001": "Second value", "P0001": "First value"},
            )


if __name__ == "__main__":
    unittest.main()
