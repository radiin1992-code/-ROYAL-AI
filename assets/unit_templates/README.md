# Unit template assets

Add clean crops of troop appearances from actual match screenshots. File names should match canonical card IDs, for example `mega_knight.png` or `hog_rider.png`.

Use:
```bash
python tools/collect_template.py screenshot.png mega_knight --box x1,y1,x2,y2 --kind unit
```

Prefer multiple examples for different animations, facing directions, levels, and visual effects. Current matching is multi-scale OpenCV template matching; it is not a trained detector and may miss or confuse troops when they overlap or are covered by effects.
