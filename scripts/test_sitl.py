"""
DRONEEXE — Task 8: SITL Automated Test Script

Chạy test tự động trên ArduPilot SITL:
  1. Kết nối SITL
  2. Test basic commands (arm, mode switch)
  3. Test takeoff/land
  4. Test waypoint mission
  5. Ghi log telemetry

Cách chạy:
  1. Khởi động SITL: scripts\\start_sitl.bat
  2. Chạy test: .venv\\Scripts\\python.exe scripts\\test_sitl.py
"""

import asyncio
import json
import time
import sys
import os
from pathlib import Path
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.handlers.mavlink_handler import MAVLinkHandler
from backend.handlers.base_handler import FlightMode, DroneType, ConnectionState


# Test results
results = []
telemetry_log = []


def log_result(test_name: str, passed: bool, message: str = ""):
    """Log a test result."""
    status = "✅ PASS" if passed else "❌ FAIL"
    results.append({"test": test_name, "passed": passed, "message": message})
    print(f"  {status} | {test_name}" + (f" — {message}" if message else ""))


async def test_connection(handler: MAVLinkHandler) -> bool:
    """Test 1: Connect to SITL."""
    print("\n── Test 1: Connection ──")

    connected = await handler.connect("tcp:127.0.0.1:5762")
    log_result("Connect to SITL", connected)

    if connected:
        tel = handler.telemetry
        log_result(
            "Heartbeat received",
            tel.connection_state == ConnectionState.CONNECTED,
            f"state={tel.connection_state.value}"
        )
    return connected


async def test_telemetry(handler: MAVLinkHandler) -> bool:
    """Test 2: Telemetry data flow."""
    print("\n── Test 2: Telemetry ──")

    await handler.start_telemetry(rate_hz=10)
    await asyncio.sleep(3)

    tel = handler.telemetry

    # Check GPS
    has_gps = tel.gps_fix >= 3
    log_result("GPS 3D Fix", has_gps, f"fix={tel.gps_fix}, sats={tel.gps_satellites}")

    # Check position
    has_position = tel.latitude != 0 and tel.longitude != 0
    log_result("GPS Position", has_position, f"({tel.latitude:.6f}, {tel.longitude:.6f})")

    # Check battery
    has_battery = tel.battery_percent > 0
    log_result("Battery data", has_battery, f"{tel.battery_percent}% / {tel.battery_voltage:.1f}V")

    # Check attitude updates
    initial_timestamp = tel.timestamp
    await asyncio.sleep(1)
    updated = handler.telemetry.timestamp > initial_timestamp
    log_result("Telemetry updating", updated)

    return has_gps and has_position


async def test_mode_switching(handler: MAVLinkHandler) -> bool:
    """Test 3: Flight mode changes."""
    print("\n── Test 3: Mode Switching ──")

    all_passed = True
    modes = [FlightMode.STABILIZE, FlightMode.ALT_HOLD, FlightMode.LOITER, FlightMode.GUIDED]

    for mode in modes:
        success = await handler.set_mode(mode)
        log_result(f"Set mode {mode.value}", success)
        all_passed = all_passed and success
        await asyncio.sleep(0.5)

    return all_passed


async def test_arm_disarm(handler: MAVLinkHandler) -> bool:
    """Test 4: Arm and disarm."""
    print("\n── Test 4: Arm / Disarm ──")

    # Set GUIDED mode first
    await handler.set_mode(FlightMode.GUIDED)
    await asyncio.sleep(1)

    # Arm
    armed = await handler.arm()
    log_result("Arm motors", armed)

    if armed:
        await asyncio.sleep(2)
        tel = handler.telemetry
        log_result("Armed state confirmed", tel.armed)

        # Disarm
        disarmed = await handler.disarm()
        log_result("Disarm motors", disarmed)
        await asyncio.sleep(1)
    else:
        log_result("Arm failed — SITL may need GPS lock", False, "Wait longer or check SITL")

    return armed


async def test_takeoff_land(handler: MAVLinkHandler) -> bool:
    """Test 5: Takeoff and land."""
    print("\n── Test 5: Takeoff & Land ──")

    # Start logging telemetry
    start_time = time.time()

    def log_telemetry(tel):
        telemetry_log.append({
            "t": round(time.time() - start_time, 2),
            "lat": tel.latitude,
            "lon": tel.longitude,
            "alt": round(tel.altitude, 2),
            "speed": round(tel.ground_speed, 2),
            "mode": tel.flight_mode,
            "armed": tel.armed,
        })

    handler.on_telemetry(log_telemetry)

    # Takeoff
    print("  🚁 Taking off to 5m...")
    success = await handler.takeoff(altitude=5.0)
    log_result("Takeoff command", success)

    if success:
        # Wait for altitude
        reached = False
        for _ in range(20):
            await asyncio.sleep(1)
            alt = handler.telemetry.altitude
            print(f"     Alt: {alt:.1f}m", end="\r")
            if alt > 4.0:
                reached = True
                break
        print()
        log_result("Reached target altitude", reached, f"alt={handler.telemetry.altitude:.1f}m")

        # Hover
        print("  ⏸️  Hovering 5s...")
        await asyncio.sleep(5)

        # Land
        print("  🛬 Landing...")
        landed = await handler.land()
        log_result("Land command", landed)

        if landed:
            for _ in range(20):
                await asyncio.sleep(1)
                alt = handler.telemetry.altitude
                if alt < 0.5:
                    break
            log_result("Landed successfully", handler.telemetry.altitude < 1.0, f"alt={handler.telemetry.altitude:.1f}m")

        await asyncio.sleep(5)  # Wait for disarm
        return reached
    return False


async def test_guided_goto(handler: MAVLinkHandler) -> bool:
    """Test 6: Guided mode goto."""
    print("\n── Test 6: Guided Goto ──")

    tel = handler.telemetry
    home_lat = tel.latitude
    home_lon = tel.longitude

    # Takeoff
    print("  🚁 Taking off to 10m...")
    await handler.takeoff(altitude=10.0)
    await asyncio.sleep(10)

    # Go 20m north
    target_lat = home_lat + 0.0002  # ~22m
    target_lon = home_lon
    print(f"  📍 Going to ({target_lat:.6f}, {target_lon:.6f})...")
    await handler.goto(target_lat, target_lon, 10.0)

    # Wait
    arrived = False
    for _ in range(30):
        await asyncio.sleep(1)
        tel = handler.telemetry
        from scripts.demo_guided import _haversine
        dist = _haversine(tel.latitude, tel.longitude, target_lat, target_lon)
        print(f"     Distance: {dist:.1f}m", end="\r")
        if dist < 3.0:
            arrived = True
            break
    print()
    log_result("Reached target waypoint", arrived, f"dist={dist:.1f}m")

    # RTL
    print("  🔙 RTL...")
    await handler.return_to_launch()
    await asyncio.sleep(20)

    return arrived


async def main():
    print("=" * 60)
    print("  DRONEEXE — SITL Automated Test Suite")
    print(f"  Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    handler = MAVLinkHandler(DroneType.ARDUPILOT)

    try:
        # Test 1: Connection
        if not await test_connection(handler):
            print("\n❌ Cannot connect to SITL. Make sure it's running!")
            print("   Run: scripts\\start_sitl.bat")
            return

        # Test 2: Telemetry
        await test_telemetry(handler)

        # Test 3: Mode switching
        await test_mode_switching(handler)

        # Test 4: Arm/Disarm
        await test_arm_disarm(handler)

        # Test 5: Takeoff/Land (only if arm works)
        arm_passed = any(r["test"] == "Arm motors" and r["passed"] for r in results)
        if arm_passed:
            await test_takeoff_land(handler)
        else:
            print("\n── Test 5: Takeoff & Land — SKIPPED (arm failed) ──")

    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted!")
        await handler.land()
    finally:
        await handler.disconnect()

    # Summary
    print("\n" + "=" * 60)
    print("  TEST SUMMARY")
    print("=" * 60)
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    failed = total - passed
    print(f"  Total: {total} | Passed: {passed} | Failed: {failed}")
    print(f"  Rate: {passed/total*100:.0f}%" if total > 0 else "  No tests run")

    # Save results
    output_dir = Path(__file__).parent.parent / "test_results"
    output_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Save test results
    results_file = output_dir / f"test_{timestamp}.json"
    with open(results_file, "w") as f:
        json.dump({"results": results, "summary": {"total": total, "passed": passed, "failed": failed}}, f, indent=2)
    print(f"\n  Results saved: {results_file}")

    # Save telemetry log
    if telemetry_log:
        log_file = output_dir / f"telemetry_{timestamp}.json"
        with open(log_file, "w") as f:
            json.dump(telemetry_log, f, indent=2)
        print(f"  Telemetry log: {log_file}")


if __name__ == "__main__":
    asyncio.run(main())
