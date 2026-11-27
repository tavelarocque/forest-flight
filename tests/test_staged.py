import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import staged  # noqa: E402


def planted():
    """Two runs of ten snapshots with the answers planted by hand."""
    dense = np.array([[10, 60, 70, 95, 80, 85, 85, 60, 75, 70],
                      [10, 50, 60, 70, 65, 90, 60, 70, 75, 80]], dtype=float)
    left = np.array([[0, 100, 100, 0, 100, 100, 100, 100, 0, 100],
                     [0, 0, 100, 100, 100, 0, 0, 0, 0, 0]], dtype=float)
    right = np.array([[0, 100, 0, 100, 100, 100, 100, 0, 100, 100],
                      [0, 100, 0, 0, 0, 100, 100, 100, 100, 100]], dtype=float)
    return {"density": dense, staged.LEFT: left, staged.RIGHT: right}


def test_rules_keep_the_planted_snapshots():
    picks, stopped_at, (patience, earliest) = staged.choose(planted(), 10)
    assert (patience, earliest) == (3, 5)
    assert list(picks["Last snapshot"]) == [9, 9]
    assert list(picks["Best at density 0.50"]) == [3, 5]  # the best dense score, checks ignored
    assert list(picks["Staged, left check only"]) == [6, 3]  # 85 twice in run one, the later wins
    # run one: snapshots 2, 5, 6, 7 and 10 pass both checks, and 6 and 7 tie on 85
    # run two: nothing passes both, so the least bad is kept, and every snapshot's worst check is 0
    assert list(picks["Staged, both checks"]) == [6, 5]


def test_stopping_rule_replays_the_snapshots_in_order():
    picks, stopped_at, _ = staged.choose(planted(), 10)
    # run one: the choice settles on snapshot 7 (index 6), three more fail to replace it, stop after snapshot 10
    # run two: no choice ever passes both checks, so training is never stopped early
    assert list(stopped_at) == [10, 10]
    val = planted()
    val["density"][0] = [10, 90, 70, 95, 80, 85, 85, 60, 75, 70]  # now snapshot 2 passes and is never beaten
    picks, stopped_at, _ = staged.choose(val, 10)
    assert stopped_at[0] == 5 and picks["Staged, both checks, stopping early"][0] == 1
    assert picks["Staged, both checks"][0] == 1


def test_a_second_copy_of_an_experiment_is_refused_and_the_lock_frees_itself(tmp_path):
    import checkpoints as m10

    first = m10.only_one_copy(tmp_path / "runs")
    with pytest.raises(SystemExit):
        m10.only_one_copy(tmp_path / "runs")
    first.close()  # what the system does when the first copy ends, however it ends
    m10.only_one_copy(tmp_path / "runs").close()
