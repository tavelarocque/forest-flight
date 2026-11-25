# M6: The flight code in C++

_forest-flight walkthrough, milestone 6. Why the pilots were ported to C++, how the port is structured, how the simulator flies the C++ code directly, and how we know the port is faithful, including the bug the tests missed at first._

## Why port working code

Everything up to this point is Python. That is the right tool for experiments and the wrong one for flight. Code that runs on a vehicle has to finish every control step on time, every time, on a small processor, and Python cannot promise that. Flight software is written in C or C++, and a project that claims to be about flight software should contain some.

The port also changes what the simulator is for. Until now the simulator and the pilot were one Python program. After this milestone the pilot is a separate compiled library and the simulator is the thing that exercises it. That arrangement has a name, software-in-the-loop testing: the real flight code runs against a simulated world. It is how flight code is tested before it goes near hardware.

## What was ported

Three pieces, about 700 lines of C++20 with no dependencies beyond the standard library.

- The two controllers from milestone 1: the cascaded position and attitude controller, and the inner rate loop, with the mixer.
- The classical gap pilot from milestone 3.
- Inference for the learned policy: the small network that turns 44 observation numbers into 4 action numbers.

Training was not ported, and there is no reason to. Training happens once on a desktop. Only inference has to run on the vehicle, and inference for this network is two matrix multiplications with a tanh between them and a third at the end.

The network's weights leave Python through a small export script, which writes them to a flat binary file with a header: a magic string, the number of layers, then each layer's shape, weights and biases. The C++ loader checks the magic string, checks that the shapes are plausible and that each layer's output size matches the next layer's input size, and refuses anything else. A test feeds it garbage and a missing file and confirms it reports failure instead of crashing.

## How the code is shaped

Three choices are worth being able to explain, because each one is a habit of flight code and not an accident.

**Planning and control are separate calls at separate rates.** The classical pilot decides where to go 50 times a second and computes rotor thrusts 500 times a second. In Python those were tangled into one function with a counter. In C++ they are two methods, `plan` and `control`, and the caller asks `plan_due` to know when to run the slow one. Real autopilots are built this way: a fast inner loop that must never be late, and slower outer loops that feed it.

**Nothing is allocated inside the loop.** Asking the operating system for memory takes an unpredictable amount of time, which is exactly what a control loop cannot tolerate. The pilot reserves its working arrays once when it is created and reuses them on every plan. The policy does the same with two scratch buffers sized to its widest layer. Vectors and rotation matrices are fixed-size arrays on the stack.

**The boundary to other languages is plain C.** The library exposes a small C interface: create a pilot, plan, control, load a policy, run it. C is the one interface every language can call. On that boundary an error is reported as a null pointer, never as a C++ exception, because an exception that escapes into code that does not understand it ends the program.

## Flying the C++ from the simulator

Python loads the compiled library through `ctypes`, its built-in way of calling C. A thin wrapper gives the C++ pilot the same interface as the Python pilot, so the evaluation harness cannot tell them apart. On every physics step the simulator hands the C++ code the vehicle's position, velocity, orientation and spin, and on planning steps the range readings. The C++ code hands back four rotor thrusts, and MuJoCo applies them.

This is the point of the exercise. The same forest can be flown twice, once by each implementation, and the two flights compared step by step.

## How we know the port is faithful

The Python code is the reference: it is the version that produced every result in milestones 1 to 4. The tests are differential, meaning they do not check the C++ against expected numbers. They check it against the reference on the same inputs.

| Check | Agreement |
|---|---|
| Both controllers on 2,000 random states | rotor thrusts within 2e-16 N |
| Classical pilot planning from random headings toward goals in every direction | heading and speed within 1e-9 |
| Classical pilot, 40 complete flights, with and without sensor noise | same outcome and same length every flight, paths within 3e-14 m |
| Policy actions on 300 observations from real flights | within 4e-7 |
| Policy, 20 complete flights | same outcome every flight, paths within 2.5e-7 m |

The numbers are not exactly zero, and the reason is worth knowing. Floating-point addition is not associative: adding the same numbers in a different order can change the last digit. The C++ adds some terms in a different order than NumPy does, so results differ around the sixteenth significant figure. Over a four second flight those differences stay around 1e-14 m. The policy differs more, around 1e-7, because it computes in 32-bit floats, as the training library does, and 32-bit floats carry about seven significant figures. Neither difference is large enough to change a single flight's outcome.

### The bug the tests missed

Tests that pass prove little on their own. They might pass because the code is right, or because they never look at the part that is wrong. The way to tell is to break the code on purpose and see whether the tests notice.

`scripts/planted_bugs.py` does this. For each of eight bugs it copies the C++ source, breaks one line, rebuilds, and runs the differential tests against the broken library. The bugs are the kind that happen in a port: a sign flipped in the mixer, a wrong matrix index in the attitude error, a missing tanh, a planner that plans one step late.

The first run caught seven of eight. The one that escaped was in the function that wraps an angle into the range from minus 180 to plus 180 degrees. C++'s `fmod` keeps the sign of its input where Python's `%` does not, so a correct port needs one extra line to lift negative results. With that line removed, every test still passed.

They passed because of the task. Every flight in the project starts near the origin and heads toward a goal in roughly the same direction, so the difference between two headings never comes near 180 degrees, and the broken branch was never executed. The code was wrong in a place the tests did not visit. A vehicle that turned around would have steered the wrong way.

The fix was a new test that plans from random headings toward goals in every direction, which exercises the wrap. All eight planted bugs are now caught. The lesson generalises: the whole time that gap existed, the test suite was green.

## How fast it runs

One control step, measured over 200,000 calls on the development laptop, an Apple silicon MacBook Air, while it was also busy training policies:

| Step | Mean | 99th percentile | Worst seen | Budget |
|---|---|---|---|---|
| Classical pilot, plan (50 Hz) | 2.1 us | 3.0 us | 10 us | 20,000 us |
| Classical pilot, control (500 Hz) | 0.04 us | 0.08 us | 1.2 us | 2,000 us |
| Policy inference (50 Hz) | 16 us | 22 us | 155 us | 20,000 us |

Here "us" is microseconds. Every step uses well under one percent of its time budget. For comparison, calling the policy through the Python training library took about 140 microseconds on the Linux machine where both were measured.

Two cautions belong with these numbers. They are from a laptop, which is far faster than the microcontroller on a small drone, so they say nothing about whether the policy would meet its deadline on board. And the worst case matters more than the mean in a control loop. A laptop's operating system can pause a program at any moment, which is where the 155 microsecond outlier comes from. A real-time system exists to bound that pause, and this is not one.

## What this milestone does not show

- The code has not run on a microcontroller. It is a desktop port.
- The observation is still assembled in Python. The policy's inference is in C++, and the code that builds its input from raw sensor data is not.
- Agreement was checked on the flights the project flies. The planted-bug result is a reminder that agreement elsewhere is not guaranteed by tests that never go there.

## Questions to be ready for

- **Why differential tests instead of hard-coded expected values?** The reference implementation already exists and has been validated by four milestones of results. Comparing against it tests every output on every input we can generate, with no numbers to maintain by hand.
- **Why are the results not bit-identical?** Floating-point addition depends on order, and the two implementations add in different orders. The policy also runs in 32-bit floats.
- **Why no memory allocation in the loop?** Allocation time is unpredictable, and a control loop needs a bound on its worst case, not a good average.
- **Why a C interface on a C++ library?** Every language can call C, and C has no exceptions to leak across the boundary.
- **What did the planted bugs teach you?** That a passing suite and a tested code path are different things. The angle-wrap bug passed every test until a test was written that turned the vehicle around.
- **Would this run on a drone's processor?** Unknown. The network needs about 22,000 multiply-adds per step, which is small, but that has to be measured on the target, not inferred from a laptop.
