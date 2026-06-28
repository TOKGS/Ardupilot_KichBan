"""
DRONEEXE Backend - DJI Tello Handler
Handles communication with DJI Tello drones via djitellopy SDK.
"""

import asyncio
import time
from typing import Optional

import cv2
import numpy as np
from loguru import logger

from .base_handler import (
    BaseDroneHandler,
    DroneType,
    FlightMode,
    ConnectionState,
    TelemetryData,
)


class DJITelloHandler(BaseDroneHandler):
    """
    Drone handler for DJI Tello.
    Uses djitellopy for communication via WiFi UDP.
    """

    def __init__(self):
        super().__init__(DroneType.DJI_TELLO)
        self._tello = None
        self._telemetry_task: Optional[asyncio.Task] = None
        self._video_streaming = False

    # --- Connection ---

    async def connect(self, connection_string: str) -> bool:
        """
        Connect to DJI Tello.
        connection_string: "wifi:<ip>" (default ip: 192.168.10.1)
        Tello must be connected via WiFi first.
        """
        try:
            from djitellopy import Tello

            self._telemetry.connection_state = ConnectionState.CONNECTING
            self._notify_telemetry()

            # Parse connection string
            parts = connection_string.split(":")
            host = parts[1] if len(parts) > 1 else "192.168.10.1"

            self._tello = Tello(host=host)

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._tello.connect)

            self._is_connected = True
            self._telemetry.connection_state = ConnectionState.CONNECTED
            self._telemetry.battery_percent = self._tello.get_battery()
            self._notify_telemetry()

            logger.info(f"Connected to DJI Tello at {host} (battery: {self._telemetry.battery_percent}%)")
            return True

        except Exception as e:
            logger.error(f"Tello connect error: {e}")
            self._telemetry.connection_state = ConnectionState.ERROR
            self._telemetry.error_message = str(e)
            self._notify_telemetry()
            return False

    async def disconnect(self) -> bool:
        await self.stop_telemetry()
        await self.stop_video_stream()
        if self._tello:
            try:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, self._tello.end)
            except Exception:
                pass
            self._tello = None
        self._is_connected = False
        self._telemetry.connection_state = ConnectionState.DISCONNECTED
        self._notify_telemetry()
        logger.info("Tello disconnected")
        return True

    # --- Basic Flight Commands ---

    async def arm(self) -> bool:
        # Tello doesn't have explicit arm — it arms on takeoff
        self._telemetry.armed = True
        self._telemetry.connection_state = ConnectionState.ARMED
        self._notify_telemetry()
        return True

    async def disarm(self) -> bool:
        self._telemetry.armed = False
        self._telemetry.connection_state = ConnectionState.CONNECTED
        self._notify_telemetry()
        return True

    async def takeoff(self, altitude: float = 2.0) -> bool:
        if not self._tello:
            return False
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._tello.takeoff)

            self._telemetry.armed = True
            self._telemetry.connection_state = ConnectionState.FLYING
            self._telemetry.flight_mode = FlightMode.ALT_HOLD.value
            self._notify_telemetry()
            logger.info("Tello takeoff")

            # Adjust to target altitude if different from default (~80cm)
            if altitude > 1.0:
                target_cm = int(altitude * 100) - 80  # Tello default takeoff is ~80cm
                if target_cm > 20:
                    await loop.run_in_executor(
                        None, self._tello.move_up, min(target_cm, 500)
                    )

            return True
        except Exception as e:
            logger.error(f"Tello takeoff error: {e}")
            return False

    async def land(self) -> bool:
        if not self._tello:
            return False
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._tello.land)
            self._telemetry.armed = False
            self._telemetry.connection_state = ConnectionState.CONNECTED
            self._telemetry.flight_mode = FlightMode.LAND.value
            self._notify_telemetry()
            logger.info("Tello landed")
            return True
        except Exception as e:
            logger.error(f"Tello land error: {e}")
            return False

    async def return_to_launch(self) -> bool:
        # Tello doesn't have RTL — just land
        logger.warning("Tello doesn't support RTL, landing instead")
        return await self.land()

    # --- Movement ---

    async def goto(self, lat: float, lon: float, alt: float) -> bool:
        # Tello doesn't have GPS — cannot go to coordinates
        logger.warning("Tello doesn't support GPS goto")
        return False

    async def move_relative(self, forward: float, right: float, down: float, yaw: float = 0) -> bool:
        if not self._tello:
            return False
        try:
            loop = asyncio.get_event_loop()

            # Convert meters to centimeters (Tello uses cm)
            fwd_cm = int(forward * 100)
            right_cm = int(right * 100)
            up_cm = int(-down * 100)  # down is positive in NED, but Tello uses up

            # Tello go command: x(cm), y(cm), z(cm), speed(cm/s)
            # x=forward, y=right, z=up
            speed = 50  # cm/s
            min_distance = 20  # Tello minimum is 20cm

            # Execute movements
            if abs(fwd_cm) >= min_distance or abs(right_cm) >= min_distance or abs(up_cm) >= min_distance:
                # Clamp to valid range
                fwd_cm = max(-500, min(500, fwd_cm)) if abs(fwd_cm) >= min_distance else 0
                right_cm = max(-500, min(500, right_cm)) if abs(right_cm) >= min_distance else 0
                up_cm = max(-500, min(500, up_cm)) if abs(up_cm) >= min_distance else 0

                if fwd_cm != 0 or right_cm != 0 or up_cm != 0:
                    await loop.run_in_executor(
                        None, self._tello.go_xyz_speed, fwd_cm, right_cm, up_cm, speed
                    )

            # Yaw rotation
            if abs(yaw) > 1:
                if yaw > 0:
                    await loop.run_in_executor(
                        None, self._tello.rotate_clockwise, int(abs(yaw))
                    )
                else:
                    await loop.run_in_executor(
                        None, self._tello.rotate_counter_clockwise, int(abs(yaw))
                    )

            return True
        except Exception as e:
            logger.error(f"Tello move error: {e}")
            return False

    async def set_velocity(self, vx: float, vy: float, vz: float, yaw_rate: float = 0) -> bool:
        if not self._tello:
            return False
        try:
            # Tello RC control: left/right, forward/backward, up/down, yaw
            # Values range from -100 to 100
            scale = 50  # Scale m/s to Tello RC values

            lr = int(max(-100, min(100, vy * scale)))     # left/right
            fb = int(max(-100, min(100, vx * scale)))     # forward/backward
            ud = int(max(-100, min(100, -vz * scale)))    # up/down (inverted)
            yaw = int(max(-100, min(100, yaw_rate * 10))) # yaw rate

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None, self._tello.send_rc_control, lr, fb, ud, yaw
            )
            return True
        except Exception as e:
            logger.error(f"Tello velocity error: {e}")
            return False

    # --- Flight Mode ---

    async def set_mode(self, mode: FlightMode) -> bool:
        # Tello doesn't have traditional flight modes
        self._telemetry.flight_mode = mode.value
        self._notify_telemetry()
        if mode == FlightMode.LAND:
            return await self.land()
        return True

    async def get_mode(self) -> FlightMode:
        return FlightMode(self._telemetry.flight_mode) if self._telemetry.flight_mode else FlightMode.STABILIZE

    # --- Telemetry ---

    async def start_telemetry(self, rate_hz: int = 10) -> bool:
        if self._telemetry_task and not self._telemetry_task.done():
            return True
        self._telemetry_task = asyncio.create_task(self._telemetry_loop(rate_hz))
        logger.info(f"Tello telemetry started at {rate_hz}Hz")
        return True

    async def stop_telemetry(self) -> bool:
        if self._telemetry_task:
            self._telemetry_task.cancel()
            try:
                await self._telemetry_task
            except asyncio.CancelledError:
                pass
            self._telemetry_task = None
        return True

    async def _telemetry_loop(self, rate_hz: int):
        """Read Tello state and update telemetry."""
        interval = 1.0 / rate_hz
        loop = asyncio.get_event_loop()

        while True:
            try:
                if not self._tello:
                    await asyncio.sleep(1)
                    continue

                self._telemetry.timestamp = time.time()
                self._telemetry.battery_percent = await loop.run_in_executor(
                    None, self._tello.get_battery
                )
                self._telemetry.altitude = await loop.run_in_executor(
                    None, self._tello.get_height
                ) / 100.0  # cm to m

                # Tello provides temperature as a proxy for motor load
                self._telemetry.ground_speed = await loop.run_in_executor(
                    None, self._tello.get_speed_x
                )

                # Attitude from IMU
                self._telemetry.roll = await loop.run_in_executor(
                    None, lambda: self._tello.get_state_field("roll")
                ) or 0
                self._telemetry.pitch = await loop.run_in_executor(
                    None, lambda: self._tello.get_state_field("pitch")
                ) or 0
                self._telemetry.yaw = await loop.run_in_executor(
                    None, lambda: self._tello.get_state_field("yaw")
                ) or 0

                self._notify_telemetry()
                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Tello telemetry error: {e}")
                await asyncio.sleep(1)

    # --- Video ---

    async def start_video_stream(self) -> bool:
        if not self._tello:
            return False
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._tello.streamon)
            self._video_streaming = True
            logger.info("Tello video stream started")
            return True
        except Exception as e:
            logger.error(f"Tello video stream error: {e}")
            return False

    async def stop_video_stream(self) -> bool:
        if not self._tello:
            return True
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._tello.streamoff)
            self._video_streaming = False
            logger.info("Tello video stream stopped")
            return True
        except Exception:
            return True

    async def get_video_frame(self) -> Optional[bytes]:
        if not self._tello or not self._video_streaming:
            return None
        try:
            loop = asyncio.get_event_loop()
            frame = await loop.run_in_executor(
                None, self._tello.get_frame_read
            )
            if frame is not None and frame.frame is not None:
                _, jpeg = cv2.imencode(".jpg", frame.frame)
                return jpeg.tobytes()
        except Exception:
            pass
        return None

    # --- Mission ---

    async def upload_mission(self, waypoints: list[dict]) -> bool:
        # Tello doesn't support waypoint missions natively
        # We'll implement sequential goto in mission executor
        logger.warning("Tello doesn't support native waypoint missions — use mission executor for sequential movement")
        return False

    async def start_mission(self) -> bool:
        return False

    async def pause_mission(self) -> bool:
        # Stop all movement
        if self._tello:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None, self._tello.send_rc_control, 0, 0, 0, 0
            )
        return True

    async def resume_mission(self) -> bool:
        return False

    async def clear_mission(self) -> bool:
        return True

    # --- Emergency ---

    async def emergency_stop(self) -> bool:
        if not self._tello:
            return False
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._tello.emergency)
            self._telemetry.armed = False
            self._telemetry.connection_state = ConnectionState.CONNECTED
            self._notify_telemetry()
            logger.warning("TELLO EMERGENCY STOP — motors killed!")
            return True
        except Exception as e:
            logger.error(f"Tello emergency stop error: {e}")
            return False
