import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.mavlink_handler import MAVLinkHandler

async def test_drone(i, port):
    print(f"[{i}] Connecting to {port}...")
    handler = MAVLinkHandler()
    connected = await handler.connect(f"tcp:127.0.0.1:{port}")
    if not connected:
        print(f"[{i}] ERROR: Cannot connect!")
        return
        
    print(f"[{i}] Connected. Target system: {handler._mavconn.target_system}")
    
    # Disable arming check
    handler._mavconn.param_set_send("ARMING_CHECK", 0)
    await asyncio.sleep(1)
    # Wait for EKF
    import asyncio
    print(f"[{i}] Waiting for EKF...")
    await asyncio.sleep(5)

    # Set GUIDED
    from core.base_handler import FlightMode
    await handler.set_mode(FlightMode.GUIDED)
    
    print(f"[{i}] Arming...")
    armed = await handler.arm()
    if not armed:
        print(f"[{i}] ERROR: Arm failed!")
        return
        
    print(f"[{i}] Takeoff...")
    took_off = await handler.takeoff(10)
    if not took_off:
        print(f"[{i}] ERROR: Takeoff failed!")
        return
        
    print(f"[{i}] SUCCESS: Took off!")

async def main():
    ports = [5772, 5782, 5792, 5802]
    tasks = [test_drone(i+1, ports[i]) for i in range(4)]
    await asyncio.gather(*tasks)

if __name__ == "__main__":
    asyncio.run(main())
