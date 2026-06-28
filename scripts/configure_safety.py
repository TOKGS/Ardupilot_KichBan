"""
DRONEEXE — Task 9: Safety Parameter Configuration

Script cấu hình các tham số an toàn cho ArduPilot.
Bao gồm: Failsafe, Geofence, và Emergency procedures.

Chạy: .venv\Scripts\python.exe scripts\configure_safety.py --sitl
"""

import asyncio
import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.handlers.mavlink_handler import MAVLinkHandler
from backend.handlers.base_handler import DroneType


# ============================================================
# SAFETY PARAMETERS
# ============================================================

SAFETY_PARAMS = {
    # ── RC Failsafe ──
    # Mất tín hiệu RC → RTL sau 1.5 giây
    "FS_THR_ENABLE": 1,          # 1 = RTL on throttle failsafe
    "FS_THR_VALUE": 975,         # Throttle PWM dưới giá trị này = failsafe
    "RC_FS_TIMEOUT": 1.5,        # Seconds before failsafe triggers

    # ── GCS/Companion Computer Failsafe ──
    # Mất kết nối GCS/CC → RTL sau 5 giây
    "FS_GCS_ENABLE": 1,          # 1 = RTL on GCS heartbeat loss
    "FS_GCS_TIMEOUT": 5,         # Seconds without heartbeat

    # ── Battery Failsafe ──
    # Pin thấp → RTL, pin critical → Land
    "BATT_FS_LOW_ACT": 2,        # 2 = RTL on low battery
    "BATT_LOW_VOLT": 14.0,       # Low voltage threshold (4S: 3.5V*4)
    "BATT_LOW_MAH": 0,           # Or use remaining mAh
    "BATT_FS_CRT_ACT": 1,        # 1 = Land on critical battery
    "BATT_CRT_VOLT": 13.2,       # Critical voltage (4S: 3.3V*4)

    # ── EKF / IMU Failsafe ──
    # EKF unhealthy → Land
    "FS_EKF_ACTION": 1,          # 1 = Land on EKF failsafe
    "FS_EKF_THRESH": 0.8,        # EKF variance threshold

    # ── Geofence ──
    # Giới hạn vùng bay
    "FENCE_ENABLE": 1,           # Enable geofence
    "FENCE_TYPE": 7,             # 1+2+4 = Alt + Circle + Polygon
    "FENCE_ALT_MAX": 50,         # Max altitude (meters)
    "FENCE_ALT_MIN": -5,         # Min altitude
    "FENCE_RADIUS": 100,         # Max radius from home (meters)
    "FENCE_ACTION": 1,           # 1 = RTL on fence breach

    # ── Crash Detection ──
    "CRASH_DETECT": 1,           # Enable crash detection

    # ── Arming Checks ──
    "ARMING_CHECK": 1,           # All pre-arm checks enabled

    # ── Kill Switch ──
    # Assign RC channel for motor kill
    # "RC7_OPTION": 31,          # Channel 7 = Motor Emergency Stop
    # Uncomment and set channel number as needed
}

# Parameters for companion computer integration (Task 7)
COMPANION_COMPUTER_PARAMS = {
    "SERIAL2_PROTOCOL": 2,       # MAVLink2 on TELEM2
    "SERIAL2_BAUD": 921,         # 921600 baud
    "SYSID_MYGCS": 1,           # GCS system ID

    # Allow guided mode commands from companion
    "GCS_PID_MASK": 0,           # Don't send PID info (reduce bandwidth)
}


async def set_parameter(handler: MAVLinkHandler, name: str, value: float) -> bool:
    """Set a single parameter on the FC."""
    if not handler._mavconn:
        return False

    try:
        from pymavlink import mavutil
        loop = asyncio.get_event_loop()

        handler._mavconn.mav.param_set_send(
            handler._mavconn.target_system,
            handler._mavconn.target_component,
            name.encode('utf-8'),
            value,
            mavutil.mavlink.MAV_PARAM_TYPE_REAL32,
        )

        # Wait for ACK
        msg = await loop.run_in_executor(
            None,
            lambda: handler._mavconn.recv_match(
                type="PARAM_VALUE", blocking=True, timeout=3
            ),
        )

        if msg and msg.param_id.rstrip('\x00') == name:
            return True
        return False

    except Exception as e:
        print(f"  ❌ Error setting {name}: {e}")
        return False


async def get_parameter(handler: MAVLinkHandler, name: str) -> float:
    """Read a parameter from the FC."""
    if not handler._mavconn:
        return -1

    try:
        from pymavlink import mavutil
        loop = asyncio.get_event_loop()

        handler._mavconn.mav.param_request_read_send(
            handler._mavconn.target_system,
            handler._mavconn.target_component,
            name.encode('utf-8'),
            -1,
        )

        msg = await loop.run_in_executor(
            None,
            lambda: handler._mavconn.recv_match(
                type="PARAM_VALUE", blocking=True, timeout=3
            ),
        )

        if msg:
            return msg.param_value
        return -1

    except Exception:
        return -1


async def configure_safety(handler: MAVLinkHandler, params: dict, category: str):
    """Apply a set of safety parameters."""
    print(f"\n{'─' * 50}")
    print(f"  Configuring: {category}")
    print(f"{'─' * 50}")

    success_count = 0
    for name, value in params.items():
        current = await get_parameter(handler, name)
        if abs(current - value) < 0.01:
            print(f"  ✅ {name} = {value} (already set)")
            success_count += 1
        else:
            ok = await set_parameter(handler, name, value)
            status = "✅" if ok else "❌"
            print(f"  {status} {name}: {current} → {value}")
            if ok:
                success_count += 1

    print(f"  Result: {success_count}/{len(params)} parameters set")
    return success_count == len(params)


async def verify_safety(handler: MAVLinkHandler):
    """Verify critical safety parameters are set correctly."""
    print(f"\n{'═' * 50}")
    print(f"  SAFETY VERIFICATION")
    print(f"{'═' * 50}")

    critical_checks = [
        ("FS_THR_ENABLE", 1, "RC Failsafe"),
        ("FS_GCS_ENABLE", 1, "GCS Failsafe"),
        ("BATT_FS_LOW_ACT", 2, "Battery Low → RTL"),
        ("BATT_FS_CRT_ACT", 1, "Battery Critical → Land"),
        ("FENCE_ENABLE", 1, "Geofence"),
        ("ARMING_CHECK", 1, "Pre-arm checks"),
    ]

    all_ok = True
    for param, expected, description in critical_checks:
        value = await get_parameter(handler, param)
        ok = abs(value - expected) < 0.01
        status = "✅" if ok else "⚠️"
        print(f"  {status} {description}: {param} = {value} (expected {expected})")
        if not ok:
            all_ok = False

    if all_ok:
        print("\n  ✅ All critical safety parameters OK!")
    else:
        print("\n  ⚠️  Some safety parameters need attention!")

    return all_ok


async def main():
    parser = argparse.ArgumentParser(description="DRONEEXE Safety Configuration")
    parser.add_argument("--sitl", action="store_true", help="Connect to SITL")
    parser.add_argument("--connection", type=str, default="", help="Connection string")
    parser.add_argument("--verify-only", action="store_true", help="Only verify, don't change")
    args = parser.parse_args()

    conn_str = "udp:127.0.0.1:14550" if args.sitl else args.connection
    if not conn_str:
        print("Usage: python scripts/configure_safety.py --sitl")
        return

    handler = MAVLinkHandler(DroneType.ARDUPILOT)
    print(f"🔌 Connecting to {conn_str}...")
    if not await handler.connect(conn_str):
        print("❌ Connection failed!")
        return

    print("✅ Connected!")

    try:
        if args.verify_only:
            await verify_safety(handler)
        else:
            await configure_safety(handler, SAFETY_PARAMS, "Safety & Failsafe")
            await configure_safety(handler, COMPANION_COMPUTER_PARAMS, "Companion Computer")
            await verify_safety(handler)

            print(f"\n{'─' * 50}")
            print("  💡 Remember to save parameters on the FC!")
            print("  In Mission Planner: Config → Full Parameter List → Write Params")
            print(f"{'─' * 50}")
    finally:
        await handler.disconnect()
        print("\n🔌 Disconnected")


if __name__ == "__main__":
    asyncio.run(main())
