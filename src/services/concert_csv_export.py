"""Pure CSV serializer for concert export rows.

Dependency-free: this module never imports the database, the ORM, or any
repository. It only requires that each row expose `date`, `city`, `venue`,
and `tour` attributes, duck-typed against whatever row type a repository
produces.
"""

import csv
import io
from typing import Iterable

CONCERT_EXPORT_HEADER = ("date", "city", "venue", "tour")
DATE_FORMAT = "%Y-%m-%d"


def _format_date(value):
    return "" if value is None else value.strftime(DATE_FORMAT)


def _format_field(value):
    return "" if value is None else value


def rows_to_csv(rows: Iterable) -> str:
    """Render `rows` as RFC 4180 CSV text with columns date,city,venue,tour.

    Always starts with the header row, even when `rows` is empty. `None`
    values render as empty fields. Quoting/escaping and the `\\r\\n` line
    terminator are handled by the stdlib `csv` module.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CONCERT_EXPORT_HEADER)

    for row in rows:
        writer.writerow(
            [
                _format_date(row.date),
                _format_field(row.city),
                _format_field(row.venue),
                _format_field(row.tour),
            ]
        )

    return buffer.getvalue()
