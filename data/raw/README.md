# `data/raw` folder

This folder is intended for **raw data** related to the company: dumps, exports, sample files, event samples, or untransformed datasets.

- **Main purpose**: serve as a landing zone or reference for original data before pipelines process it.
- **Contents**: `telemetry_YYYY-MM-DD.csv`, one day of telemetry each, written by [`scripts/nightly_export.py`](../../scripts/nightly_export.py). It holds personal data, so git ignores it.
- **Recommendation**: document each dataset’s origin, format, expected size, privacy/PII considerations, and how it is versioned (ideally avoiding sensitive data in the repository).

> _Spanish version: [README.es.md](./README.es.md)._
