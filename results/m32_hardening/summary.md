
=== Milestone 32 Analysis (240 records from results.jsonl) ===

--- Track A: RangeMemoryFilter (zero-shot on unified) ---
Scenario                   No Mem (mean [min-max])    Range Mem (mean [min-max])    Delta
clean_dense_w20             73.3% [64.0-80.5%]         69.0% [58.0-75.5%]           -4.2pp
centre5_sparse_calm         71.5% [65.0-82.5%]         72.7% [66.0-80.0%]           +1.2pp
centre5_dense_w10           30.1% [22.5-44.5%]         30.8% [23.0-39.0%]           +0.6pp
left_half_dense_w10         63.9% [43.5-88.0%]         67.5% [49.5-83.5%]           +3.7pp
right_half_dense_w10        70.3% [49.0-88.0%]         68.2% [44.5-87.5%]           -2.1pp
blocked_left5_sparse_w10    99.4% [99.0-100.0%]        99.2% [98.0-100.0%]          -0.2pp

--- Track B: VIO Drift, Scale Error, and Dropouts (dense 0.80, wind 20%) ---
Cell                     SR mean [min-max]          Trip%   IsoP%   IsoR%  Unlat%
(baseline clean nomon)    73.3% [64.0-80.5%]     n/a     n/a     n/a     n/a
vio_clean_mon             73.3% [64.0-80.5%]         0.0%    0.0%    0.0%    0.0%
vio_drift_0.05            72.2% [62.0-83.0%]          n/a     n/a     n/a     n/a
vio_drift_0.10            67.3% [62.0-78.0%]          n/a     n/a     n/a     n/a
vio_drift_0.20            50.4% [39.5-58.5%]          n/a     n/a     n/a     n/a
vio_scale_p15             77.1% [68.0-83.5%]          n/a     n/a     n/a     n/a
vio_scale_m15             56.7% [41.0-66.5%]          n/a     n/a     n/a     n/a
vio_scale_p30             78.1% [67.5-87.5%]          n/a     n/a     n/a     n/a
vio_freeze_0.5s_nomon     61.1% [52.0-71.0%]          n/a     n/a     n/a     n/a
vio_freeze_0.5s_mon       59.6% [47.5-70.5%]        45.5%   27.4%    2.6%    9.1%
vio_freeze_1.0s_mon       38.2% [29.0-51.5%]        72.8%   40.6%    7.3%   15.8%
vio_zero_0.5s_nomon       18.2% [13.5-22.0%]          n/a     n/a     n/a     n/a
vio_zero_0.5s_mon         18.4% [15.0-25.5%]        87.2%   62.3%    0.1%   49.6%
