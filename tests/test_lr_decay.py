import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def test_wander_metrics_match_known_series():
    import lr_decay as m23

    # 2 runs, 6 snapshots; second half is indices 3, 4, 5
    arr = np.array([
        [0.0, 0.0, 0.0, 50.0, 60.0, 55.0],  # diffs: 10, 5 -> mean 7.5; span 10
        [0.0, 0.0, 0.0, 70.0, 70.0, 70.0],  # diffs: 0, 0 -> mean 0.0; span 0
    ])
    move, span = m23.wander_metrics(arr)
    assert np.allclose(move, [7.5, 0.0])
    assert np.allclose(span, [10.0, 0.0])


def test_lr_decay_recipe_adds_only_linear_schedule():
    import long_training as m17
    import lr_decay as m23

    assert m23.RECIPE[:-2] == m17.RECIPE
    assert m23.RECIPE[-2:] == ("--lr-schedule", "linear")
