# Two-Way Weather–Chemistry Coupling Formulation

This document records the physical equations, assumptions, and sign conventions implemented in [coupling_service.py](../backend/app/services/coupling_service.py).

## 1. Chemistry → Meteorology Feedbacks

1. **Aerosol Optical Depth (AOD₅₅₀)**
   - Uses observed/CAMS AOD when available; otherwise estimates from surface PM2.5, hygroscopic growth $f(\text{RH})$, and mixing depth scale height $H_{\text{scale}}$:
     $$f(\text{RH}) = 1 + 0.22 \kappa \frac{\text{RH}}{1 - \text{RH}}, \quad \kappa = 0.25$$
     $$\tau_{550} = \text{clip}\left((\text{PM}_{2.5} \times 10^{-3}) \cdot 3.5 \cdot f(\text{RH}) \cdot H_{\text{scale}},\ 0.05,\ 3.0\right)$$

2. **Shortwave Radiative Attenuation (Beer–Lambert)**
   $$\Delta SW = SW_0 \cdot \left(\max(0.62,\ \exp(-0.24 \cdot \max(0, \tau_{550} - 0.25) \cdot w_{\text{clear}})) - 1\right)$$

3. **Surface Temperature Response ($\Delta T$)**
   - **Daytime ($SW_0 > 40\text{ W/m}^2$)**: Aerosol dimming cools the surface (negative $\Delta T$, bounded at $-2.4^\circ\text{C}$), stronger under calm winds.
   - **Nighttime ($SW_0 \le 40\text{ W/m}^2$)**: Weak positive longwave trapping ($\Delta T \in [0, +0.35^\circ\text{C}]$) under severe aerosol loading and calm winds.

4. **Inversion & PBL Suppression**
   - Surface cooling strengthens positive lapse rates $dT/dz$ (capped physically), reducing buoyancy flux and suppressing Planetary Boundary Layer height $H_{\text{PBL}}$ (minimum $85\text{ m}$).

## 2. Meteorology → Chemistry Feedbacks

1. **Vertical Mixing Dilution**
   - Damped inverse-PBL scaling $(H_{\text{PBL},0} / H_{\text{PBL}})^{0.42}$ bounded in $[0.82, 1.32]$ to avoid unphysical blowup.
2. **Hygroscopic / Aqueous Secondary Aerosol Enhancement**
   - Applied when $\text{RH} \ge 75\%$, $T \le 22^\circ\text{C}$, and $\text{PM}_{2.5} > 80\ \mu\text{g/m}^3$.
3. **Wet Deposition Scavenging**
   - Exponential washout during precipitation events ($P > 0.1\text{ mm/h}$).
4. **Photochemical O₃ Response**
   - Scales nonlinearly with shortwave flux ratio $SW/SW_0$, temperature kinetics, and NOx titration.

## 3. Numerical Solution

Fixed-point under-relaxation ($\omega = 0.55$) runs up to `COUPLING_MAX_ITERATIONS` until $|\text{PM}_{2.5}^{(k)} - \text{PM}_{2.5}^{(k-1)}| < 0.5\ \mu\text{g/m}^3$.
