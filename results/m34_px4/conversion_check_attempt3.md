# Milestone 34, check 1: forest conversion

5 check forests (seeds 39,900,000 to 39,900,004), 10 poses each, 50 poses in all.
Beams that hit a tree in MuJoCo: 250 of 260 within 0.05 m in Gazebo (worst error 3.596 m).
Beams that hit nothing in MuJoCo: 960 of 967 read at least 3.95 m in Gazebo.
Grazing beams (within half a ray width of a trunk edge, not scored): 23, of which 21 agreed anyway.
Poses where the excluded rear beam hit a tree in MuJoCo: 16.
Largest down-beam error: 0.0000 m.

Result: FAIL (pass rule: every scored tree hit within 0.05 m and every scored open beam at least 3.95 m).
