# Milestone 34, check 1: forest conversion

5 check forests (seeds 39,900,000 to 39,900,004), 10 poses each, 50 poses in all.
Beams that hit a tree in MuJoCo: 254 of 272 within 0.05 m in Gazebo (worst error 3.588 m).
Beams that hit nothing in MuJoCo: 961 of 978 read at least 3.95 m in Gazebo.
Poses where the excluded rear beam hit a tree in MuJoCo: 16.
Largest down-beam error: 0.0000 m.

Result: FAIL (pass rule: every tree hit within 0.05 m).
