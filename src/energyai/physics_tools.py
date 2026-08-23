"""OpenOA / FLORIS / pvlib tools (Decision #8): Skills 1-5 physics analysis.

These are direct Orchestrator tools (not Wiki/DB Agent delegation), reusing
db_tools.query_kagent_db for SCADA data. Constants below capture the A1/A2/A5
turbine and plant specs from docs/FiveSkills.md, plus new assumptions not in
that document (generic Ct curve, default turbine layout, solar site
coordinates) - each tool discloses which assumptions it used.
"""

from __future__ import annotations

import copy
import math
import warnings

import numpy as np
import pandas as pd
import pvlib
from floris import FlorisModel
from openoa.utils.filters import range_flag, unresponsive_flag
from openoa.utils.power_curve.functions import IEC
from pvlib.location import Location

from energyai.db_tools import GJ01_SOLAR_DC_CAPACITY_KW, query_kagent_db

# --- A1/A2 turbine constants (docs/FiveSkills.md) -----------------------------

REFERENCE_WIND_SPEEDS_MS = [0, 2.9, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 12.5, 25.0, 25.1, 50.0]
REFERENCE_POWER_KW = [0, 0, 15, 85, 210, 420, 720, 1100, 1550, 1980, 2300, 2450, 2500, 2500, 0, 0]
ROTOR_DIAMETER_M = 132.0
HUB_HEIGHT_M = 90.0

# New assumption (not in FiveSkills.md): generic Ct curve for a 2-2.5 MW class
# IEC Class II turbine, used for FLORIS wake modeling (estimate_wake_losses).
GENERIC_CT_CURVE = [0, 0, 0.80, 0.82, 0.83, 0.82, 0.80, 0.77, 0.73, 0.68, 0.60, 0.50, 0.42, 0.06, 0, 0]

# New assumption: default turbine grid layout (no real coordinates in the data)
DEFAULT_N_TURBINES = 80
TURBINE_SPACING_M = 5 * ROTOR_DIAMETER_M  # 5 rotor diameters

# A5 hybrid solar plant constants (150 MW DC / 130 MW AC, PR 0.82)
SOLAR_AC_CAPACITY_KW = 130_000
SOLAR_PERFORMANCE_RATIO = 0.82

# New assumption: approximate site coordinates (Surajbari/Rajkot corridor, A4)
SOLAR_SITE_LATITUDE = 22.8
SOLAR_SITE_LONGITUDE = 70.6
SOLAR_SITE_TZ = "Asia/Kolkata"
SOLAR_SITE_ALTITUDE_M = 50


# --- Skill 1: SCADA QC ----------------------------------------------------------


def run_scada_qc(turbine_id: str, start_date: str, end_date: str) -> dict:
    """Flag out-of-range power, frozen wind-speed sensor, and flatline RPM (Skill 1)."""
    rows = query_kagent_db(
        "SELECT timestamp, wind_speed_ms, active_power_kw, rotor_rpm "
        "FROM turbine_performance WHERE turbine_id = ? AND timestamp BETWEEN ? AND ? "
        "ORDER BY timestamp",
        (turbine_id, f"{start_date} 00:00:00", f"{end_date} 23:59:59"),
    )
    period = {"start": start_date, "end": end_date}
    if not rows:
        return {"metric": "scada_qc", "turbine_id": turbine_id, "period": period, "records": 0}

    df = pd.DataFrame(rows)
    out_of_range = range_flag(df["active_power_kw"], lower=-50, upper=2600)
    frozen_wind = unresponsive_flag(df["wind_speed_ms"], threshold=3)
    flatline_rpm = (df["rotor_rpm"] == 0) & (df["active_power_kw"] > 0)

    def _timestamps(mask: pd.Series) -> list[str]:
        return df.loc[mask, "timestamp"].head(20).tolist()

    return {
        "metric": "scada_qc",
        "turbine_id": turbine_id,
        "period": period,
        "records": len(df),
        "out_of_range_power_count": int(out_of_range.sum()),
        "out_of_range_power_timestamps": _timestamps(out_of_range),
        "frozen_wind_speed_count": int(frozen_wind.sum()),
        "frozen_wind_speed_timestamps": _timestamps(frozen_wind),
        "flatline_rotor_rpm_count": int(flatline_rpm.sum()),
        "flatline_rotor_rpm_timestamps": _timestamps(flatline_rpm),
        "assumption": (
            "Out-of-range check flags active_power_kw outside [-50, 2600] kW "
            "(rated 2,500 kW + margin, docs/FiveSkills.md A1/A8). Frozen-sensor "
            "check flags wind_speed_ms unchanged for >=3 consecutive 10-minute "
            "intervals (OpenOA unresponsive_flag, A8). Flatline-RPM check flags "
            "rotor_rpm == 0 while active_power_kw > 0 (A8/A9 sensor-fault "
            "signature). Timestamp lists are capped at 20 entries each."
        ),
    }


# --- Skill 2: Power curve analysis ----------------------------------------------


def analyze_power_curve(turbine_id: str, start_date: str, end_date: str) -> dict:
    """Bin observed power vs wind speed (IEC method-of-bins) and compare to A2 (Skill 2)."""
    rows = query_kagent_db(
        "SELECT wind_speed_ms, active_power_kw FROM turbine_performance "
        "WHERE turbine_id = ? AND timestamp BETWEEN ? AND ? AND wind_speed_ms IS NOT NULL",
        (turbine_id, f"{start_date} 00:00:00", f"{end_date} 23:59:59"),
    )
    period = {"start": start_date, "end": end_date}
    if not rows:
        return {"metric": "power_curve_analysis", "turbine_id": turbine_id, "period": period, "records": 0}

    df = pd.DataFrame(rows)
    binned = IEC(windspeed_col="wind_speed_ms", power_col="active_power_kw", bin_width=0.5, data=df)

    comparison = []
    for ws_point, ref_kw in zip(REFERENCE_WIND_SPEEDS_MS, REFERENCE_POWER_KW):
        if not (3.0 <= ws_point <= 12.5):
            continue
        observed_kw = float(binned(np.array([ws_point]))[0])
        deviation_pct = (observed_kw - ref_kw) / ref_kw * 100 if ref_kw else 0.0
        comparison.append(
            {
                "wind_speed_ms": ws_point,
                "reference_power_kw": ref_kw,
                "observed_power_kw": round(observed_kw, 1),
                "deviation_percent": round(deviation_pct, 1),
            }
        )

    # Exclude near-cut-in bins (reference power < 200 kW) from the average: with
    # such small reference values, percentage deviation is dominated by noise.
    rated_range = [c for c in comparison if c["reference_power_kw"] >= 200]
    avg_deviation = sum(c["deviation_percent"] for c in rated_range) / len(rated_range)

    return {
        "metric": "power_curve_analysis",
        "turbine_id": turbine_id,
        "period": period,
        "records": len(df),
        "comparison": comparison,
        "average_deviation_percent": round(avg_deviation, 1),
        "assumption": (
            "Observed curve: OpenOA IEC 61400-12-1 method-of-bins (0.5 m/s bins) "
            "on active_power_kw vs wind_speed_ms. Reference curve: generic IEC "
            "Class II 2.5 MW power curve (docs/FiveSkills.md A2). "
            "average_deviation_percent covers wind speeds >= 5 m/s (reference "
            "power >= 200 kW) to avoid percentage-error noise near cut-in; a "
            "persistent negative value in the 6-10% range is consistent with the "
            "yaw-misalignment patterns documented for T001/T002 (A2/A9)."
        ),
    }


# --- Skill 3/4: Wake loss estimation ---------------------------------------------


def _grid_layout(n_turbines: int) -> tuple[list[float], list[float]]:
    cols = math.ceil(math.sqrt(n_turbines))
    layout_x, layout_y = [], []
    for idx in range(n_turbines):
        row, col = divmod(idx, cols)
        layout_x.append(col * TURBINE_SPACING_M)
        layout_y.append(row * TURBINE_SPACING_M)
    return layout_x, layout_y


def _turbine_definition() -> dict:
    return {
        "turbine_type": "GE_2.5-132",
        "rotor_diameter": ROTOR_DIAMETER_M,
        "hub_height": HUB_HEIGHT_M,
        "TSR": 8.0,
        "operation_model": "simple",
        "power_thrust_table": {
            "wind_speed": REFERENCE_WIND_SPEEDS_MS,
            "power": REFERENCE_POWER_KW,
            "thrust_coefficient": GENERIC_CT_CURVE,
            "ref_air_density": 1.225,
            "ref_tilt": 0.0,
        },
    }


def estimate_wake_losses(
    wind_speed_ms: float,
    wind_direction_deg: float,
    turbulence_intensity: float,
    n_turbines: int = DEFAULT_N_TURBINES,
) -> dict:
    """FLORIS steady-state wake simulation for GJ01-WIND (Skill 3/4 loss attribution)."""
    layout_x, layout_y = _grid_layout(n_turbines)
    config = copy.deepcopy(FlorisModel.get_defaults())
    config["farm"] = {
        "layout_x": layout_x,
        "layout_y": layout_y,
        "turbine_type": [_turbine_definition()] * n_turbines,
    }
    config["flow_field"]["wind_directions"] = [wind_direction_deg]
    config["flow_field"]["wind_speeds"] = [wind_speed_ms]
    config["flow_field"]["turbulence_intensities"] = [turbulence_intensity]

    fmodel = FlorisModel(config)
    with warnings.catch_warnings():
        # FLORIS computes a wind-shear derivative via np.power(..., where=z != 0)
        # without `out=`; numpy warns about uninitialized memory even though the
        # rotor-height grid never has z == 0, so the output is always fully populated.
        warnings.filterwarnings("ignore", message="'where' used without 'out'", category=UserWarning)
        fmodel.run()
        farm_power_with_wake_kw = float(fmodel.get_farm_power()[0]) / 1000
        per_turbine_kw = (fmodel.get_turbine_powers()[0] / 1000).round(1).tolist()

        fmodel.run_no_wake()
        farm_power_no_wake_kw = float(fmodel.get_farm_power()[0]) / 1000

    wake_loss_kw = farm_power_no_wake_kw - farm_power_with_wake_kw
    wake_loss_percent = (wake_loss_kw / farm_power_no_wake_kw * 100) if farm_power_no_wake_kw else 0.0

    return {
        "metric": "wake_losses",
        "inputs": {
            "wind_speed_ms": wind_speed_ms,
            "wind_direction_deg": wind_direction_deg,
            "turbulence_intensity": turbulence_intensity,
            "n_turbines": n_turbines,
        },
        "farm_power_with_wake_kw": round(farm_power_with_wake_kw, 1),
        "farm_power_no_wake_kw": round(farm_power_no_wake_kw, 1),
        "wake_loss_kw": round(wake_loss_kw, 1),
        "wake_loss_percent": round(wake_loss_percent, 2),
        "per_turbine_power_kw": per_turbine_kw,
        "assumptions": [
            "Turbine: GE 2.5-132, 80 x 2,500 kW (docs/FiveSkills.md A1), power "
            "curve per A2 with 1.225 kg/m^3 reference air density.",
            "Thrust coefficient (Ct) curve: not specified in FiveSkills.md - a "
            "generic curve for a 2-2.5 MW IEC Class II turbine is assumed "
            "(GENERIC_CT_CURVE in physics_tools.py).",
            "Layout: not specified in FiveSkills.md - turbines are placed on a "
            f"square grid spaced {TURBINE_SPACING_M:.0f} m (5 rotor diameters) "
            f"apart, {math.ceil(math.sqrt(n_turbines))} per row.",
            "Wake model: FLORIS default Gauss-Curl Hybrid (GCH).",
        ],
    }


# --- Skill 4/5: Solar clear-sky energy --------------------------------------------


def estimate_solar_clearsky_energy(
    date: str,
    dc_capacity_kw: float = GJ01_SOLAR_DC_CAPACITY_KW,
    ac_capacity_kw: float = SOLAR_AC_CAPACITY_KW,
    performance_ratio: float = SOLAR_PERFORMANCE_RATIO,
) -> dict:
    """pvlib clear-sky AC energy estimate for GJ01-SOLAR on `date` (Skill 4/5)."""
    site = Location(SOLAR_SITE_LATITUDE, SOLAR_SITE_LONGITUDE, tz=SOLAR_SITE_TZ, altitude=SOLAR_SITE_ALTITUDE_M)
    times = pd.date_range(f"{date} 00:00", f"{date} 23:00", freq="1h", tz=SOLAR_SITE_TZ)
    clearsky = site.get_clearsky(times, model="ineichen")
    solar_position = site.get_solarposition(times)
    poa_global = pvlib.irradiance.get_total_irradiance(
        surface_tilt=SOLAR_SITE_LATITUDE,
        surface_azimuth=180,
        solar_zenith=solar_position["apparent_zenith"],
        solar_azimuth=solar_position["azimuth"],
        dni=clearsky["dni"],
        ghi=clearsky["ghi"],
        dhi=clearsky["dhi"],
    )["poa_global"]

    e_dc_kwh = poa_global / 1000 * dc_capacity_kw  # 1-hour timesteps
    e_ac_kwh = e_dc_kwh.clip(upper=ac_capacity_kw) * performance_ratio
    total_ac_kwh = float(e_ac_kwh.sum())

    return {
        "metric": "solar_clearsky_energy",
        "date": date,
        "dc_capacity_kw": dc_capacity_kw,
        "ac_capacity_kw": ac_capacity_kw,
        "performance_ratio": performance_ratio,
        "clearsky_ac_energy_kwh": round(total_ac_kwh, 1),
        "equivalent_cuf_percent": round(total_ac_kwh / (dc_capacity_kw * 24) * 100, 2),
        "hourly_ac_energy_kwh": [round(v, 1) for v in e_ac_kwh.tolist()],
        "assumptions": [
            f"Site location: lat={SOLAR_SITE_LATITUDE}, lon={SOLAR_SITE_LONGITUDE} - "
            "not specified in FiveSkills.md; approximated to the Surajbari/Rajkot "
            "wind corridor, Gujarat (A4's region).",
            "Clear-sky irradiance: pvlib Ineichen model, fixed-tilt array "
            "(tilt = latitude, south-facing azimuth = 180 deg).",
            "E_AC per hour = min(POA_global/1000 * dc_capacity_kw, ac_capacity_kw) "
            "* performance_ratio; defaults (150,000 kW DC / 130,000 kW AC / PR "
            "0.82) are the A5 hybrid-plant values.",
            "This is a clear-sky theoretical maximum (no cloud cover) - compare "
            "against actual/expected generation to gauge cloud or curtailment "
            "losses (Skill 4/5).",
        ],
    }
