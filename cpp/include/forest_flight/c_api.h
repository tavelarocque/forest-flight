/* C interface, so the simulator (Python, through ctypes) can fly the C++ flight code.
   All arrays are caller-owned. rot is a row-major 3x3 body-to-world rotation matrix. */
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

typedef struct ff_gap_pilot ff_gap_pilot;
typedef struct ff_policy ff_policy;

ff_gap_pilot* ff_gap_pilot_create(double cruise, double clearance, double horizon, int plan_every);
void ff_gap_pilot_destroy(ff_gap_pilot* pilot);
void ff_gap_pilot_reset(ff_gap_pilot* pilot);
int ff_gap_pilot_plan_due(const ff_gap_pilot* pilot);
int ff_gap_pilot_num_beams(const ff_gap_pilot* pilot);
void ff_gap_pilot_plan(ff_gap_pilot* pilot, const double* pos, const double* rot,
                       const double* ranges, int n_ranges, const double* goal);
/* The heading (rad, world frame) and speed (m/s) chosen by the last plan. */
double ff_gap_pilot_heading(const ff_gap_pilot* pilot);
double ff_gap_pilot_speed(const ff_gap_pilot* pilot);
void ff_gap_pilot_control(ff_gap_pilot* pilot, const double* pos, const double* vel,
                          const double* rot, const double* omega, const double* goal,
                          double* thrusts_out);

void ff_cascaded_control(const double* pos, const double* vel, const double* rot,
                         const double* omega, const double* target_pos, double target_yaw,
                         double* thrusts_out);
void ff_rate_control(double thrust, const double* rate_cmd, const double* omega, double* thrusts_out);

/* Returns NULL on failure. */
ff_policy* ff_policy_load(const char* path);
void ff_policy_destroy(ff_policy* policy);
int ff_policy_observation_size(const ff_policy* policy);
void ff_policy_act(ff_policy* policy, const float* observation, float* action_out);

#ifdef __cplusplus
}
#endif
