# Model artifacts

No detector weights or hand-card classifier weights are committed. A usable
Android build needs both models:

1. `royal_ai_detector.tflite` for battlefield units, buildings, spells,
   evolutions, heroes, and tower objects.
2. `royal_ai_hand_classifier.tflite` for the four visible hand cards, with a
   class list matching the canonical card keys.

A battlefield detector alone does not identify the four cards in the player's
hand. Both models must be trained on licensed data and validated on held-out
footage from multiple devices before live automation can be enabled.

## Training

Arena detector:
```bash
python -m pip install -r training/requirements.txt
python training/train_detector.py --data datasets/clash_royale/data.yaml --output models/royal_ai_detector
```

Hand-card classifier:
```bash
python training/train_hand_classifier.py --data datasets/card_crops --output models/royal_ai_hand_classifier
```

The public Hugging Face dataset
`SudhishNeel/clash-royale-detection` advertises 208 arena classes, but its
license field is `other`; its redistribution/training terms must be clarified
before use. The public Roboflow dataset with CC BY 4.0 advertises 107 classes
and notes imperfect annotations and incomplete coverage, so it is insufficient
for a full-card model by itself.

Only copy validated exported models and their class manifests into
`android/app/src/main/assets/`. The Android adapter remains fail-closed while
either required model or its decoder is missing.
