# Mechanical Mounting, Bore-Sighting & Strain-Relief Notes

## 1. Pan/Tilt Gimbal & Center of Gravity (CG)
- Mount the camera and 5 mW laser diode module as close to the **tilt pivot axis** as possible to minimize rotational inertia and static holding torque on the tilt servo.
- Keep the turret base weighted or clamped to the bench during Stage 4 PID step-response testing; an unsecured lightweight base will shift during fast pan slews and corrupt step-response measurements.

## 2. Camera-to-Laser Bore-Sighting
- Mount the 5 mW laser pointer rigidly parallel to the camera optical axis with minimal offset (ideally within `15–25 mm` above or beside the lens).
- Because of small parallax offset between the camera lens and the laser emitter, calibrate lock-on alignment at your primary bench test distance (e.g., `1.5 m – 2.5 m`) and apply a configurable pixel offset `(OFFSET_X_PX, OFFSET_Y_PX)` in `mpu_linux/src/sam_turret_mpu/config.py` if needed.

## 3. Moving-Harness Strain Relief
Pan and tilt motion repeatedly flexes the tilt servo lead, camera USB cable, and laser wires. Poor strain relief causes intermittent ground drops, servo glitching, or USB camera disconnects.
- **Anchor Before Motion:** Zip-tie or clamp the camera USB cable and laser harness to the stationary base **before** the pan axis, and again on the pan yoke **before** the tilt axis.
- **Service Loops:** Leave a gentle, smooth U-shaped service loop across both the pan and tilt axes with enough slack to cover the full mechanical travel (`±90°` pan, `±45°` tilt) without pulling taut.
- **Flexible Wire Gauge:** Prefer fine-stranded silicone-jacketed wire (22–24 AWG) for the moving laser leads rather than stiff solid-core hookup wire.
- **Wago 221 Anchor:** Mount the Wago 221 distribution blocks securely to the stationary base plate so moving harness tension never pulls on lever connectors.

## 4. Mechanical Travel Limits (Software-Enforced in `config.h`)
Before running closed-loop tracking in Stage 4, hand-sweep the unpowered gimbal (or slowly step servo microseconds in Stage 2) to record hard-stop angles, then inset software limits in `mcu_stm32/sam_turret_mcu/config.h` by at least **5–10°** so the servos never stall against brackets or cables.
