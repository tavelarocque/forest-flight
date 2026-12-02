/* C interface, so the simulator (Python, through ctypes) can fly the C++ flight code.
   All arrays are caller-owned. rot is a row-major 3x3 body-to-world rotation matrix. */
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

typedef struct ff_gap_pilot ff_gap_pilot;
typedef struct ff_policy ff_policy;
typedef struct ff_wind_estimator ff_wind_estimator;
typedef struct ff_accel_wind_estimator ff_accel_wind_estimator;
typedef struct ff_tilt_wind_estimator ff_tilt_wind_estimator;
typedef struct ff_wind_monitor ff_wind_monitor;
typedef struct ff_range_memory ff_range_memory;
typedef struct ff_unified_obs ff_unified_obs;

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

/* Wind estimators (velocity, accelerometer, tilt). */
ff_wind_estimator* ff_wind_estimator_create(double motor_lag, double smoothing, double control_step, int n_ranges);
void ff_wind_estimator_destroy(ff_wind_estimator* est);
void ff_wind_estimator_reset(ff_wind_estimator* est);
void ff_wind_estimator_update_obs(ff_wind_estimator* est, const float* obs, int n_obs, double* est_out);

ff_accel_wind_estimator* ff_accel_wind_estimator_create(double motor_lag, double smoothing, double control_step, int n_ranges);
void ff_accel_wind_estimator_destroy(ff_accel_wind_estimator* est);
void ff_accel_wind_estimator_reset(ff_accel_wind_estimator* est);
void ff_accel_wind_estimator_update_obs(ff_accel_wind_estimator* est, const float* obs, int n_obs,
                                        const double* specific_force, double* est_out);

ff_tilt_wind_estimator* ff_tilt_wind_estimator_create(double motor_lag, double smoothing, double control_step, int n_ranges);
void ff_tilt_wind_estimator_destroy(ff_tilt_wind_estimator* est);
void ff_tilt_wind_estimator_reset(ff_tilt_wind_estimator* est);
void ff_tilt_wind_estimator_update_obs(ff_tilt_wind_estimator* est, const float* obs, int n_obs, double* est_out);

/* Wind consistency monitor: fallback 0=blank, 1=reference, 2=isolate; isolated 0=none, 1=primary, 2=reference. */
ff_wind_monitor* ff_wind_monitor_create(double threshold, int trip_steps, int warmup_steps, int latch,
                                        int fallback, double isolate_margin, double isolate_max_err,
                                        int isolate_steps, int isolate_warmup,
                                        double isolate_unlatch_err, int isolate_unlatch_steps);
void ff_wind_monitor_destroy(ff_wind_monitor* mon);
void ff_wind_monitor_reset(ff_wind_monitor* mon);
void ff_wind_monitor_check(ff_wind_monitor* mon, const double* primary, const double* reference,
                           const double* arbiter, double* out);
int ff_wind_monitor_tripped(const ff_wind_monitor* mon);
int ff_wind_monitor_trip_step(const ff_wind_monitor* mon);
int ff_wind_monitor_isolated(const ff_wind_monitor* mon);
int ff_wind_monitor_isolate_step(const ff_wind_monitor* mon);
int ff_wind_monitor_ever_isolated(const ff_wind_monitor* mon);
int ff_wind_monitor_unlatch_count(const ff_wind_monitor* mon);

/* Ego-centric range memory filter. */
ff_range_memory* ff_range_memory_create(double ttl, double half_width_deg, double min_store_range,
                                        double max_store_range, double min_project_range,
                                        double z_band, double control_step, int only_fill_clear);
void ff_range_memory_destroy(ff_range_memory* mem);
void ff_range_memory_reset(ff_range_memory* mem);
void ff_range_memory_update(ff_range_memory* mem, const double* rot, const double* vel_body,
                            const double* ranges_in, int n_ranges, double* ranges_out);

/* 96-float unified observation builder. */
ff_unified_obs* ff_unified_obs_create(void);
void ff_unified_obs_destroy(ff_unified_obs* builder);
void ff_unified_obs_reset(ff_unified_obs* builder);
void ff_unified_obs_record_action(ff_unified_obs* builder, const double* action4);
void ff_unified_obs_build(ff_unified_obs* builder, const double* vel_body, const double* rot,
                          const double* omega, const double* pos, const double* goal,
                          const double* ranges_norm, int n_ranges, const double* wind_shown,
                          float* obs_out);

#ifdef __cplusplus
}
#endif
