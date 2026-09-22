# Data provenance

This file is rendered by `packages/data/provenance.py` from source bytes and the pipeline manifest.

The canonical backend is `real_olist`. The source snapshot is `2018-10-17`, defined as the maximum purchase timestamp's date. It is an observation convention, not a claim that purchase collection continued uniformly through the date.

Olist, Brazilian E-Commerce Public Dataset, is available from [the publisher's Kaggle page](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). The source archive was downloaded through Kaggle's public dataset download endpoint on 2026-09-22. See `data/LICENSE` for source and derivative restrictions.

The ingestion fingerprint is `1ef0ef5468fdf4603387b33feb00b2c0a03baa8669079cb744c8d8c8cc579a80`. It hashes each canonical filename followed by its original CSV bytes in the order declared by the loader. Raw CSVs remain unchanged; accepted partitions and quarantine are derived copies.

| Source CSV | Raw rows | SHA-256 |
| --- | ---: | --- |
| `olist_orders_dataset.csv` | 99441 | `8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf` |
| `olist_customers_dataset.csv` | 99441 | `983a422239e1712ded753b3bf9ecf47dc73f144d306029dcfa99e70a226883d2` |
| `olist_order_items_dataset.csv` | 112650 | `0bc4d068c4fe38cbb01bd90e8746e3c613fe7b4baef75fab7b0e329701c3e279` |
| `olist_order_payments_dataset.csv` | 103886 | `4f713964f2815dbbaa40b9488268c55aac3627bfce5aa96cf58d1f3616de3cc0` |
| `olist_order_reviews_dataset.csv` | 99224 | `012b61c7593e34f51fa614efdf802b9c7056ce6aae5307ddb93236e7cfc797d7` |
| `olist_products_dataset.csv` | 32951 | `3e6569628a17fbc75fd206ee357b59e20364b9afa90f5b6cd5b4d624c58aa9cc` |
| `olist_sellers_dataset.csv` | 3095 | `1f643d2b950373b85735e7794b20986f528d7a000432e7c6f9bcbb44d0846a0e` |
| `olist_geolocation_dataset.csv` | 1000163 | `b514f6fc991b9566aeba02aa5d67e2c3630f034b60a0e05aa0d082a3b66d88d6` |
| `product_category_name_translation.csv` | 71 | `a81f0d1f27b27e7293f761bc79e3ce8f348ee39c4b3ed3e49bde38f478586278` |

The downloaded archive SHA-256 is `967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784`.

Anonymized customer and seller identifiers are source keys. The pipeline does not add names, email addresses, or other identifying fields. Raw review text is used as published by Olist.

Order-item value is aggregated before payments and reviews are joined. A review ID reused across orders is preserved using a composite review/order key. Invalid timestamp rows and orphan children remain in quarantine; missing dimensions become null with the repair rule recorded.

The generator is an independent synthetic backend for reproducible tests. Its distributions, phrase-library limitations, and injected defect patterns are documented in `data/generator/README.md` and its per-run manifest. Synthetic figures must retain their backend label.

## Geography

The Brazil polygons are extracted from [Natural Earth's admin-1 source](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson), retrieved on `2026-09-22`. Source SHA-256: `22d0e3ad85eb3e27f17cabf8ba2d50e554fbc27a87796ff891d958185da62fb5`.

Filtering `adm0_a3='BRA'` retains 27 states including the Federal District. Polygon coordinates and rings are unchanged. The `uf` property is copied from the official ISO subdivision code and used to join warehouse state abbreviations. No shapes were invented or simplified.

Natural Earth declares its map data [public domain](https://www.naturalearthdata.com/about/terms-of-use/). The normalized extract is saved in `data/geo/brazil-states.geojson` and copied to the browser bundle.
