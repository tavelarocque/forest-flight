# Longer training: a departure from the plan

Written 2026-11-27, after the run. The pre-registration in `docs/prereg_m17.md` is not
changed. No result was changed and nothing was flown again.

## What happened

Two copies of `scripts/long_training.py` ran at the same time for part of the night and
wrote into the same working folders.

- The first copy was started in the background at 23:16 on Nov 26. It trained all ten
  runs, flew all 2,700 cells and wrote the summary at 03:51.
- A second copy was started in a terminal at 23:41. It skipped runs 8000 and 8100,
  which were finished, and began retraining from run 8200. It stopped with an error at
  00:35, in run 8500, when a snapshot it expected was missing.
- The script has no guard against a second copy. Each copy deletes the working folder
  of a run it finds unfinished and starts that run again, and both save snapshots under
  the same file names. That is why the second copy found a file missing.

The times below are read from the files on the Mac (when each working folder, training
log and snapshot was created and last written).

| Run | What the file times show | Snapshots the experiment used |
|---|---|---|
| 8000, 8100 | Finished before the second copy started | All from the first copy |
| 8200 | Both copies trained it. The second finished last and saved its own twenty | All from the second copy |
| 8300 | Both copies trained it. The first finished last and saved what was in the folder | 1 to 11 as written by the second copy, 12 to 20 by the first |
| 8400 | Both copies trained it. The first finished last, having rewritten every file | All from the first copy |
| 8500 | The second copy stopped here. The first went on alone and rewrote every file | All from the first copy |
| 8600 to 8900 | Trained after the second copy had stopped | All from the first copy |

Every flight was flown by the first copy between 01:34 and 03:51, after the second copy
had stopped and all 200 snapshot files were final.

## Does it matter?

Only if two trainings with the same seed and settings can save different snapshots. If
training is repeatable exactly, it makes no difference which copy wrote a file.

Checks made, all on the Mac:

1. All 200 snapshot files in `policies/long_training/` open cleanly, and each records
   the seed in its name and a step count of 260,000 times its snapshot number.
2. All ten training logs are complete to 5,200,000 steps and record the intended
   settings: motor lag drawn from 30 to 130 ms, eight past commands shown, wind drawn
   from 0 to 15% of weight.
3. Run 8300, the one run whose snapshots came from two copies, was trained again on
   its own from nothing on the morning of Nov 27, with no other copy running. Its
   twenty new snapshots were compared with the twenty the experiment used, weight by
   weight, by `scripts/long_training_integrity.py`: 20 of 20 snapshots identical in
   all 52,361 weights. The retraining took 10.2 minutes.

So training on this machine is repeatable bit for bit, including across the point in
run 8300 where the two copies' files meet. The snapshots the experiment flew are the
ones a single clean run would have saved, and the results stand as recorded.

## What was changed afterwards

- `scripts/checkpoints.py` gained `only_one_copy`, a lock that makes an experiment
  refuse to start while another copy is working in the same folder.
  `scripts/long_training.py` uses it. A test covers it. The lock does not touch
  training, flying or scoring, and the summary rebuilt after the change is identical
  to the one the run wrote.
- The retrained copy of run 8300 was a check only. It was not used for any result and
  its files were deleted after the comparison.
