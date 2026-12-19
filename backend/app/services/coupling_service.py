"""Two-way Weather–Chemistry Coupling Engine (Physics-Guided Approximation).

Models bidirectional feedbacks between meteorology and atmospheric chemistry:

Chemistry -> Meteorology:
  1. Aerosol radiative attenuation of incoming shortwave radiation (Beer-Lambert law
     with hygroscopic growth f(RH) dependent on relative humidity).
  2. Surface temperature response:
     - Daytime: aerosol dimming cools the surface (negative ΔT), stronger under low wind.
     - Nighttime: optional weak longwave trapping/blanketing (small positive ΔT) when
       aerosol loading is extreme under calm conditions.
  3. Atmospheric stability / inversion strength perturbation from surface cooling.
  4. Planetary Boundary Layer (PBL) height suppression response (capped physically).

Meteorology -> Chemistry:
  1. Vertical mixing dilution governed by updated PBL height (ventilation constraint).
  2. Horizontal wind speed advection & dispersion response.
  3. Hygroscopic / aqueous secondary aerosol growth at elevated RH (winter Delhi NCR).
  4. Wet scavenging during precipitation events.
  5. Photochemical ozone (O3) response to updated solar radiation, temperature, and NOx titration.

Clearly labeled as 'physics_guided_ml_approximation' (NOT an actual WRF-Chem run).
"""
from __future__ import annotations

import math
from typing import Any, Optional

from app.config import get_settings
from app.utils.aqi import compute_cpcb_aqi
from app.utils.meteorology import classify_inversion, pasquill_stability_class


class WeatherChemistryCoupler:
    def __init__(self) -> None:
        self.settings = get_settings()

    @staticmethod
    def hygroscopic_growth_factor(rh_pct: float) -> float:
        """Simplified κ-Köhler-inspired aerosol scattering growth factor f(RH)."""
        rh_clamped = max(10.0, min(95.0, rh_pct)) / 100.0
        # Moderate kappa ~0.25 representative of mixed urban + secondary Delhi NCR aerosol
        kappa = 0.25
        return 1.0 + kappa * (rh_clamped / max(0.08, 1.0 - rh_clamped)) * 0.22

    @staticmethod
    def estimate_aod_from_pm25(pm25: float, rh_pct: float, pbl_m: float, base_aod: Optional[float] = None) -> float:
        """Estimate column AOD at 550 nm from surface PM2.5 when satellite AOD is unavailable."""
        if base_aod is not None and base_aod > 0.01:
            return max(0.05, min(3.5, base_aod))
        f_rh = WeatherChemistryCoupler.hygroscopic_growth_factor(rh_pct)
        # Scale height in km (clamped 0.25 - 1.8 km)
        scale_km = max(0.25, min(1.8, pbl_m / 1000.0))
        # Mass extinction efficiency ~3.5 m²/g dry fine PM
        ext_km_inv = (pm25 * 1e-3) * 3.5 * f_rh
        return max(0.05, min(3.0, ext_km_inv * scale_km))

    def couple_hour(
        self,
        met_state: dict[str, Any],
        chem_state: dict[str, Any],
        hour_ist: int = 12,
        max_iterations: Optional[int] = None,
        tolerance: Optional[float] = None,
    ) -> dict[str, Any]:
        """Iteratively resolve coupled weather–chemistry state for a single hour."""
        iters = max_iterations or self.settings.coupling_max_iterations
        tol = tolerance if tolerance is not None else self.settings.coupling_convergence_tol

        # Base (uncoupled) states
        t0 = float(met_state.get("temperature_c") if met_state.get("temperature_c") is not None else 18.0)
        rh0 = max(5.0, min(100.0, float(met_state.get("relative_humidity_pct") or 60.0)))
        ws0 = max(0.2, float(met_state.get("wind_speed_ms") or 2.0))
        wd0 = float(met_state.get("wind_direction_deg") or 300.0)
        sol0 = max(0.0, float(met_state.get("solar_radiation_wm2") or 0.0))
        pbl0 = max(80.0, min(3200.0, float(met_state.get("pbl_height_m") or 450.0)))
        inv0 = float(met_state.get("inversion_strength_c_per_100m") or 0.0)
        precip0 = max(0.0, float(met_state.get("precipitation_mm") or 0.0))
        cc0 = max(0.0, min(100.0, float(met_state.get("cloud_cover_pct") or 15.0)))

        pm25_0 = max(1.0, float(chem_state.get("pm25") if chem_state.get("pm25") is not None else 50.0))
        pm10_0 = max(pm25_0, float(chem_state.get("pm10") if chem_state.get("pm10") is not None else pm25_0 * 1.7))
        nox_0 = max(1.0, float(chem_state.get("nox") if chem_state.get("nox") is not None else 35.0))
        o3_0 = max(1.0, float(chem_state.get("o3") if chem_state.get("o3") is not None else 35.0))
        base_aod = chem_state.get("aod_550")

        # Current coupled estimates
        t_c = t0
        sol_c = sol0
        pbl_c = pbl0
        inv_c = inv0
        pm25_c = pm25_0
        pm10_c = pm10_0
        nox_c = nox_0
        o3_c = o3_0
        aod_c = self.estimate_aod_from_pm25(pm25_0, rh0, pbl0, base_aod)

        relax = 0.55  # Under-relaxation for numerical stability
        converged = False
        used_iters = 0
        trace: list[dict[str, float]] = []

        # Cloud attenuation reduces direct aerosol radiative forcing contrast
        clear_sky_weight = max(0.25, 1.0 - 0.65 * (cc0 / 100.0))

        for k in range(1, iters + 1):
            used_iters = k
            prev_pm25 = pm25_c

            # --- 1) Chemistry -> Meteorology ---
            aod_c = self.estimate_aod_from_pm25(pm25_c, rh0, pbl_c, base_aod=None if k > 1 else base_aod)
            # Excess aerosol optical depth relative to moderate background (0.25)
            excess_aod = max(0.0, aod_c - 0.25)
            # Beer-Lambert shortwave attenuation (bounded max 38% reduction)
            sw_factor = max(0.62, math.exp(-0.24 * excess_aod * clear_sky_weight))
            sol_new = sol0 * sw_factor
            delta_sol = sol_new - sol0

            # Surface temperature response:
            # - Daytime: shortwave dimming cools surface (typical -0.2 to -2.2 °C under severe Delhi haze)
            # - Nighttime: slight longwave blanketing (+0.05 to +0.35 °C) under extreme aerosol loading
            if sol0 > 40.0:
                wind_damp = max(0.35, min(1.0, 2.2 / (ws0 + 1.0)))
                delta_t = max(-2.4, (delta_sol / 145.0) * wind_damp)
            else:
                delta_t = min(0.35, 0.09 * excess_aod * (1.0 if ws0 < 2.5 else 0.4))
            t_new = t0 + delta_t

            # Inversion strength response: cooling surface strengthens near-surface temperature inversion
            # Positive feedback strongest during morning/evening transitions & low winds
            if delta_t < 0:
                inv_new = inv0 + min(0.55, abs(delta_t) * 0.22 * (1.0 if ws0 < 3.5 else 0.45))
            else:
                # Weak nighttime longwave warming slightly eases surface cooling
                inv_new = inv0 - min(0.08, delta_t * 0.12)
            inv_new = max(-1.0, min(2.6, inv_new))

            # PBL height response: reduced surface buoyancy flux & stronger inversion cap PBL growth
            delta_sol_ratio = 1.0 if sol0 < 20.0 else (sol_new / max(1.0, sol0))
            inv_excess = max(0.0, inv_new - inv0)
            buoyancy_factor = 1.0 - (1.0 - delta_sol_ratio) * 0.48
            inv_suppression = 1.0 / (1.0 + inv_excess * 0.72)
            pbl_target = pbl0 * buoyancy_factor * inv_suppression
            pbl_new = max(85.0, min(3200.0, pbl_target))

            # Relax meteorological updates
            sol_c = sol_c + relax * (sol_new - sol_c)
            t_c = t_c + relax * (t_new - t_c)
            inv_c = inv_c + relax * (inv_new - inv_c)
            pbl_c = pbl_c + relax * (pbl_new - pbl_c)

            # --- 2) Meteorology -> Chemistry ---
            # Vertical mixing dilution: ratio of baseline PBL to coupled PBL (exponent damped < 1 for advection/deposition)
            dilution_ratio = max(0.82, min(1.32, (pbl0 / max(80.0, pbl_c)) ** 0.42))
            # Wind-driven ventilation modulation
            wind_vent = 1.0 if ws0 >= 2.2 else (1.0 + 0.08 * ((2.2 - ws0) / 2.2))
            # Hygroscopic / aqueous secondary inorganic aerosol enhancement (high RH winter episodes)
            rh_chem_factor = 1.0 + (0.09 if (rh0 >= 75.0 and t_c <= 22.0 and pm25_0 > 80.0) else 0.0)
            # Wet deposition scavenging when raining
            wet_scav = max(0.45, math.exp(-0.22 * precip0)) if precip0 > 0.1 else 1.0

            pm25_target = pm25_0 * dilution_ratio * wind_vent * rh_chem_factor * wet_scav
            pm25_target = max(1.0, min(950.0, pm25_target))

            # Coarse fraction PM10 is slightly less hygroscopic than PM2.5; preserve PM10 >= PM2.5
            coarse_0 = max(0.0, pm10_0 - pm25_0)
            coarse_target = coarse_0 * (dilution_ratio ** 0.75) * max(0.55, wet_scav)
            pm10_target = max(pm25_target, min(1400.0, pm25_target + coarse_target))

            # NOx mixes similarly with PBL height, slightly less wet-scavenged
            nox_target = max(1.0, min(600.0, nox_0 * (dilution_ratio ** 0.85) * (0.94 if precip0 > 0.5 else 1.0)))

            # Photochemical O3 responds to updated solar radiation, surface temperature, and NOx titration
            j_ratio = (sol_c / max(10.0, sol0)) if sol0 > 30.0 else 1.0
            temp_k_factor = 1.0 + 0.015 * (t_c - t0)
            nox_titration = 1.0 - min(0.18, max(0.0, (nox_target - nox_0) / max(40.0, nox_0) * 0.35))
            if sol0 > 30.0:
                o3_target = o3_0 * (0.65 + 0.35 * j_ratio) * temp_k_factor * nox_titration
            else:
                o3_target = o3_0 * nox_titration
            o3_target = max(1.0, min(420.0, o3_target))

            pm25_c = pm25_c + relax * (pm25_target - pm25_c)
            pm10_c = max(pm25_c, pm10_c + relax * (pm10_target - pm10_c))
            nox_c = nox_c + relax * (nox_target - nox_c)
            o3_c = o3_c + relax * (o3_target - o3_c)

            diff = abs(pm25_c - prev_pm25)
            trace.append(
                {
                    "iteration": k,
                    "pm25": round(pm25_c, 2),
                    "pbl_m": round(pbl_c, 1),
                    "solar_wm2": round(sol_c, 1),
                    "temp_c": round(t_c, 2),
                    "inversion_c_per_100m": round(inv_c, 3),
                    "delta_pm25_iter": round(diff, 3),
                }
            )
            if diff < tol:
                converged = True
                break

        delta_pm25 = pm25_c - pm25_0
        delta_pbl = pbl_c - pbl0
        delta_sol = sol_c - sol0
        delta_temp = t_c - t0
        delta_inv = inv_c - inv0
        delta_o3 = o3_c - o3_0

        # Dimensionless feedback amplification gain (0 = no feedback, >0 = positive accumulation)
        feedback_gain = round(delta_pm25 / max(1.0, pm25_0), 4)
        aqi_val, aqi_cat, dominant = compute_cpcb_aqi(
            pm25=pm25_c, pm10=pm10_c, no2=nox_c / 1.45, o3=o3_c
        )
        stability = pasquill_stability_class(sol_c, ws0, cc0, is_day=(sol_c > 20.0))

        return {
            "coupling_mode": "physics_guided_ml_approximation",
            "converged": converged,
            "iterations": used_iters,
            "trace": trace,
            "uncoupled": {
                "pm25": round(pm25_0, 2),
                "pm10": round(pm10_0, 2),
                "nox": round(nox_0, 2),
                "o3": round(o3_0, 2),
                "temperature_c": round(t0, 2),
                "solar_radiation_wm2": round(sol0, 1),
                "pbl_height_m": round(pbl0, 1),
                "inversion_strength_c_per_100m": round(inv0, 3),
            },
            "coupled": {
                "pm25": round(pm25_c, 2),
                "pm10": round(pm10_c, 2),
                "nox": round(nox_c, 2),
                "o3": round(o3_c, 2),
                "aqi": aqi_val,
                "aqi_category": aqi_cat,
                "dominant_pollutant": dominant,
                "aod_550": round(aod_c, 3),
                "temperature_c": round(t_c, 2),
                "relative_humidity_pct": round(rh0, 1),
                "wind_speed_ms": round(ws0, 2),
                "wind_direction_deg": round(wd0, 1),
                "solar_radiation_wm2": round(sol_c, 1),
                "pbl_height_m": round(pbl_c, 1),
                "inversion_strength_c_per_100m": round(inv_c, 3),
                "inversion_classification": classify_inversion(inv_c),
                "stability_class": stability,
            },
            "deltas": {
                "delta_solar_wm2": round(delta_sol, 2),
                "delta_surface_temp_c": round(delta_temp, 3),
                "delta_inversion_strength": round(delta_inv, 4),
                "delta_pbl_height_m": round(delta_pbl, 2),
                "delta_pm25_ugm3": round(delta_pm25, 2),
                "delta_o3_ugm3": round(delta_o3, 2),
                "feedback_gain": feedback_gain,
            },
            "assumptions": {
                "radiative_model": "Beer-Lambert SW attenuation with hygroscopic growth f(RH) (κ=0.25)",
                "nighttime_feedback": "Weak positive longwave blanketing when excess AOD>0 under low winds",
                "mixing_model": "Damped PBL dilution exponent (0.42) preventing unphysical blowup",
                "chemistry_note": "Photostationary O3 scaling with SW radiation, temperature, and NOx titration",
                "model_disclaimer": "Physics-guided parameterized coupling — NOT a full WRF-Chem 3D Eulerian simulation.",
            },
        }
