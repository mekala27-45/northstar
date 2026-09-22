# Northstar visual validation

The requested paper and ink surfaces and categorical colors are preserved. The wrapper enforces the brief's contrast, normal-vision distance, simulated color-vision distance, and ordered-ramp rules, and checks that the categorical tokens occur in the stylesheet. Detailed measurements are generated into `artifacts/palette-validation.json`.

The inherited cityflow validator also contains a separate lightness-or-chroma heuristic. Some pairs in the supplied palette fail that heuristic even when their normal and simulated color-vision distances pass. These failures remain visible as advisory diagnostics. The application does not claim that every inherited heuristic passed, and does not silently change the requested colors.

Lines also use dash patterns and hollow markers, all series are named, every mark exposes its exact value, and every chart has a sortable table view. Text uses ink tokens rather than series colors. The first categorical slots are checked across every pair for scatter and geographic use. The ordered cobalt subset is checked separately as a magnitude encoding.

The Source font files are installed at build time from Fontsource and emitted by Next's local font loader. There are no runtime font requests to another host. Source Serif uses its weight and optical-size variable font.
