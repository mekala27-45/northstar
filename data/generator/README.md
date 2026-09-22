# Synthetic source fixture

The generator in `packages/data/generator.py` writes canonical Olist CSV columns.
It is used automatically when the real source files are absent and explicitly by
the test suite. It never overwrites a real download. Each run writes a manifest
beside its CSV files with the seed, snapshot, designed defect frequencies, and
actual source row counts.

Daily order volumes follow a Poisson distribution with linear growth, a repeating
monthly wave, weekday effects and a promotion spike. Product prices are
lognormal. Customer and seller locations use perturbed state-capital centroids.
The opening period is intentionally sparse. Some customers return, some sellers
exit, some orders contain several categories, and some payments are split.

Delivery time varies with distance and seller. Review scores are drawn from
different distributions for late and on-time deliveries. Portuguese review text
comes from a small declared phrase library. Text model performance on this
fixture is a software check, not evidence of real-world language performance.

Deliberate defects include reused review IDs, one duplicated review row,
coordinates outside the Brazil bounds, delivered orders without a timestamp,
deliveries preceding purchase, invalid product measurements, sparse months, and
unobserved outcomes at the right boundary. Contracts preserve every original
row in the source CSVs and preserve affected rows with their rule in quarantine.

Synthetic files are generated under `data/generated/`. The canonical build uses
the real Olist backend when all source CSVs are present under `data/raw/`.
