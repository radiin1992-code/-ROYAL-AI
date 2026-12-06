# Model artifacts

No detector weights are committed. A valid Android model must be trained on a
licensed dataset, exported to TensorFlow Lite, and validated on held-out footage
from multiple devices. Arena unit detection and hand-card classification are
separate tasks; a battlefield detector alone does not identify the four cards
in the player's hand.

The public Hugging Face dataset
`SudhishNeel/clash-royale-detection` advertises 208 arena classes, but its
license field is `other`; its redistribution/training terms must be clarified
before use. The public Roboflow dataset with CC BY 4.0 advertises 107 classes
and notes imperfect annotations and incomplete coverage, so it is insufficient
for a full-card model by itself.

Use the pipeline in `training/` only with a dataset whose license permits the
intended training and distribution.
