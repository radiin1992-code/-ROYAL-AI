# Card template assets

Add clean crops of the actual four-card hand UI here. File names must match canonical card IDs used by the strategy, for example `mega_knight.png`, `hog_rider.png`, and `zap.png`.

Use:
```bash
python tools/collect_template.py screenshot.png mega_knight --box x1,y1,x2,y2 --kind card
```

Capture multiple clean samples across supported screen sizes if the art or crop changes. Avoid overlays, selection highlights, labels, damage numbers, and compression artifacts. A template set is a manually labeled visual reference dataset, not a trained neural network. Recognition should remain disabled until all four slots are confidently identified.
