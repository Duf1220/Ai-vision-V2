"""Memory layout of the three shared-memory pages published by Assetto Corsa Rally.

AC Rally publishes the same three pages as Assetto Corsa Competizione (``acpmf_physics``,
``acpmf_graphics``, ``acpmf_static``) with an ACC-compatible layout. Everything is little-endian;
every physics field is a 4-byte int or float, so the physics page is a plain sequence of fields.
"""
import struct

# name, type ("i" = int32, "f" = float32), number of values
PHYSICS_FIELDS = (
    ("packet_id", "i", 1), ("gas", "f", 1), ("brake", "f", 1), ("fuel", "f", 1), ("gear", "i", 1),
    ("rpm", "i", 1), ("steer_angle", "f", 1), ("speed_kmh", "f", 1), ("velocity", "f", 3),
    ("g_force", "f", 3), ("wheel_slip", "f", 4), ("wheel_load", "f", 4), ("wheel_pressure", "f", 4),
    ("wheel_angular_speed", "f", 4), ("tyre_wear", "f", 4), ("tyre_dirty_level", "f", 4),
    ("tyre_core_temp", "f", 4), ("camber_rad", "f", 4), ("suspension_travel", "f", 4), ("drs", "i", 1),
    ("tc", "f", 1), ("heading", "f", 1), ("pitch", "f", 1), ("roll", "f", 1), ("cg_height", "f", 1),
    ("car_damage", "f", 5), ("number_of_tyres_out", "i", 1), ("pit_limiter_on", "i", 1), ("abs", "f", 1),
    ("kers_charge", "f", 1), ("kers_input", "f", 1), ("autoshifter_on", "i", 1), ("ride_height", "f", 2),
    ("turbo_boost", "f", 1), ("ballast", "f", 1), ("air_density", "f", 1), ("air_temp", "f", 1),
    ("road_temp", "f", 1), ("local_angular_vel", "f", 3), ("final_ff", "f", 1),
    ("performance_meter", "f", 1), ("engine_brake", "i", 1), ("ers_recovery_level", "i", 1),
    ("ers_power_level", "i", 1), ("ers_heat_charging", "i", 1), ("ers_is_charging", "i", 1),
    ("kers_current_kj", "f", 1), ("drs_available", "i", 1), ("drs_enabled", "i", 1),
    ("brake_temp", "f", 4), ("clutch", "f", 1), ("tyre_temp_i", "f", 4), ("tyre_temp_m", "f", 4),
    ("tyre_temp_o", "f", 4), ("is_ai_controlled", "i", 1), ("tyre_contact_point", "f", 12),
    ("tyre_contact_normal", "f", 12), ("tyre_contact_heading", "f", 12), ("brake_bias", "f", 1),
    ("local_velocity", "f", 3), ("p2p_activation", "i", 1), ("p2p_status", "i", 1),
    ("current_max_rpm", "i", 1), ("mz", "f", 4), ("fz", "f", 4), ("my", "f", 4), ("slip_ratio", "f", 4),
    ("slip_angle", "f", 4), ("tc_in_action", "i", 1), ("abs_in_action", "i", 1),
    ("suspension_damage", "f", 4), ("tyre_temp_extra", "f", 4), ("water_temp", "f", 1),
    ("brake_pressure", "f", 4), ("front_brake_compound", "i", 1), ("rear_brake_compound", "i", 1),
    ("pad_life", "f", 4), ("disc_life", "f", 4), ("ignition_on", "i", 1), ("starter_engine_on", "i", 1),
    ("is_engine_running", "i", 1), ("kerb_vibration", "f", 1), ("slip_vibration", "f", 1),
    ("g_vibration", "f", 1), ("abs_vibration", "f", 1),
)

# name, byte offset, type ("i", "f" or "s" = UTF-16 string), number of values / characters.
# Only a part of the page is described: the fields below are the ones with a known use in AC Rally.
GRAPHICS_FIELDS = (
    ("packet_id", 0, "i", 1), ("status", 4, "i", 1), ("session", 8, "i", 1),
    ("completed_laps", 132, "i", 1), ("position", 136, "i", 1), ("current_time_ms", 140, "i", 1),
    ("last_time_ms", 144, "i", 1), ("best_time_ms", 148, "i", 1), ("session_time_left", 152, "f", 1),
    ("distance_traveled", 156, "f", 1), ("is_in_pit", 160, "i", 1),
    ("normalized_car_position", 248, "f", 1), ("active_cars", 252, "i", 1),
    ("car_coordinates", 256, "f", 180), ("car_id", 976, "i", 60), ("player_car_id", 1216, "i", 1),
)

# The player name fields that follow `track` are deliberately not described here.
STATIC_FIELDS = (
    ("sm_version", 0, "s", 15), ("ac_version", 30, "s", 15), ("number_of_sessions", 60, "i", 1),
    ("num_cars", 64, "i", 1), ("car_model", 68, "s", 33), ("track", 134, "s", 33),
)

PHYSICS_SIZE, GRAPHICS_SIZE, STATIC_SIZE = 800, 1588, 784      # bytes mapped from each page
PAGE_NAMES = {"physics": "acpmf_physics", "graphics": "acpmf_graphics", "static": "acpmf_static"}


def _sequential(fields):
    out, off = {}, 0
    for name, kind, count in fields:
        out[name] = (off, struct.Struct("<%d%s" % (count, kind)), kind, count)
        off += 4 * count
    return out, off


def _explicit(fields):
    out = {}
    for name, off, kind, count in fields:
        st = struct.Struct("<%d%s" % (count, kind)) if kind != "s" else None
        out[name] = (off, st, kind, count)
    return out


PHYSICS, PHYSICS_USED = _sequential(PHYSICS_FIELDS)
GRAPHICS = _explicit(GRAPHICS_FIELDS)
STATIC = _explicit(STATIC_FIELDS)
assert PHYSICS_USED <= PHYSICS_SIZE, PHYSICS_USED
