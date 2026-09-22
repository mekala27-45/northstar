# Contributing

Run the Python, warehouse and web checks before proposing changes. A new question
must declare its metric definition, maturity rule, baseline, validation evidence and
specific limitation. Keep source-backed outputs reproducible. Numeric prose belongs
in a template or computed question result, never in a hand-edited published file.

When fixing a defect, include the failing example and verify the independent output.
Test that a gate rejects deliberate violations and absent evidence, as well as clean
inputs. External programs require an availability probe and a named pytest marker.

Commit coherent changes with conventional prefixes. Record real decisions when they
happen. Do not manufacture reversals, failed experiments, usage results or authorship
history to make the portfolio sound more human. Label optional tools as unavailable
until they actually run. Preserve Olist's data attribution and noncommercial terms.
