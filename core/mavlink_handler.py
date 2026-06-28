"""
DRONEEXE Core - MAVLink Handler
Giao tiếp với ArduPilot/PX4 drone qua giao thức MAVLink.
Sử dụng thư viện pymavlink.
"""

import asyncio
import math
import time
from typing import Optional

from loguru import logger

from .base_handler import (
    BaseDroneHandler,
    DroneType,
    FlightMode,
    ConnectionState,
    TelemetryData,
)


# MAVLink flight mode mappings for ArduPilot Copter
_ARDUPILOT_MODES = {
    FlightMode.STABILIZE: 0,
    FlightMode.ALT_HOLD: 2,
    FlightMode.LOITER: 5,
    FlightMode.GUIDED: 4,
    FlightMode.AUTO: 3,
    FlightMode.RTL: 6,
    FlightMode.LAND: 9,
}

_ARDUPILOT_MODE_NAMES = {v: k for k, v in _ARDUPILOT_MODES.items()}


class MAVLinkHandler(BaseDroneHandler):
    """
    Drone handler for ArduPilot/PX4 via MAVLink protocol.
    Uses pymavlink for communication.
    """

    def __init__(self, drone_type: DroneType = DroneType.ARDUPILOT):
        super().__init__(drone_type)
        self._mavconn = None
        self._telemetry_task: Optional[asyncio.Task] = None
        self._last_command_acks = {}

    # --- Connection ---

    async def connect(self, connection_string: str) -> bool:
        """
        Connect to ArduPilot/PX4 drone via MAVLink.
        Examples:
          - "udp:127.0.0.1:14550" (SITL default)
          - "tcp:127.0.0.1:5760"
          - "serial:COM3:57600"
        """
        try:
            from pymavlink import mavutil

            self._telemetry.connection_state = ConnectionState.CONNECTING
            self._notify_telemetry()

            # Parse connection string
            parts = connection_string.split(":")
            proto = parts[0]

            if proto == "udp":
                mav_str = f"udpin:{parts[1]}:{parts[2]}"
            elif proto == "tcp":
                mav_str = f"tcp:{parts[1]}:{parts[2]}"
            elif proto == "serial":
                baud = int(parts[2]) if len(parts) > 2 else 57600
                mav_str = parts[1]
                self._mavconn = mavutil.mavlink_connection(mav_str, baud=baud)
            else:
                raise ValueError(f"Unsupported protocol: {proto}")

            if proto != "serial":
                self._mavconn = mavutil.mavlink_connection(mav_str)

            # Wait for heartbeat
            logger.info(f"Waiting for heartbeat from {connection_string}...")
            loop = asyncio.get_event_loop()
            heartbeat = await loop.run_in_executor(
                None,
                lambda: self._mavconn.wait_heartbeat(timeout=10),
            )

            if heartbeat is None:
                logger.error("No heartbeat received — connection timeout")
                self._telemetry.connection_state = ConnectionState.ERROR
                self._telemetry.error_message = "No heartbeat received"
                self._notify_telemetry()
                return False

            self._is_connected = True
            self._telemetry.connection_state = ConnectionState.CONNECTED
            self._notify_telemetry()

            logger.info(
                f"Connected to {connection_string} "
                f"(system {self._mavconn.target_system}, "
                f"component {self._mavconn.target_component})"
            )

            # Request data streams
            self._request_data_streams()

            # Start telemetry loop automatically
            await self.start_telemetry(rate_hz=5)

            return True

        except Exception as e:
            logger.error(f"MAVLink connect error: {e}")
            self._telemetry.connection_state = ConnectionState.ERROR
            self._telemetry.error_message = str(e)
            self._notify_telemetry()
            return False

    async def disconnect(self) -> bool:
        await self.stop_telemetry()
        if self._mavconn:
            self._mavconn.close()
            self._mavconn = None
        self._is_connected = False
        self._telemetry.connection_state = ConnectionState.DISCONNECTED
        self._notify_telemetry()
        logger.info("MAVLink disconnected")
        return True

    def _request_data_streams(self):
        """Request all data streams from the autopilot."""
        if not self._mavconn:
            return
        from pymavlink import mavutil

        self._mavconn.mav.request_data_stream_send(
            self._mavconn.target_system,
            self._mavconn.target_component,
            mavutil.mavlink.MAV_DATA_STREAM_ALL,
            10,  # rate Hz
            1,   # start
        )

    # --- Basic Flight Commands ---

    async def arm(self) -> bool:
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            self._last_command_acks.pop(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, None)
            self._mavconn.mav.command_long_send(
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                0, 1, 0, 0, 0, 0, 0, 0,
            )

            ack = await self._wait_command_ack(
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM
            )
            if ack:
                self._telemetry.armed = True
                self._telemetry.connection_state = ConnectionState.ARMED
                self._notify_telemetry()
                logger.info("Drone armed")
            return ack

        except Exception as e:
            logger.error(f"Arm error: {e}")
            return False

    async def disarm(self) -> bool:
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            self._last_command_acks.pop(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, None)
            self._mavconn.mav.command_long_send(
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                0, 0, 0, 0, 0, 0, 0, 0,
            )

            ack = await self._wait_command_ack(
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM
            )
            if ack:
                self._telemetry.armed = False
                self._telemetry.connection_state = ConnectionState.CONNECTED
                self._notify_telemetry()
                logger.info("Drone disarmed")
            return ack

        except Exception as e:
            logger.error(f"Disarm error: {e}")
            return False

    async def takeoff(self, altitude: float = 2.0) -> bool:
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            await self.set_mode(FlightMode.GUIDED)

            # Retry arming up to 3 times to allow EKF to initialize
            for attempt in range(3):
                if not self._telemetry.armed:
                    if await self.arm():
                        break
                    logger.warning(f"Arm attempt {attempt+1} failed. Retrying...")
                    await asyncio.sleep(2)
            
            if not self._telemetry.armed:
                logger.error("Failed to arm drone after 3 attempts.")
                return False

            await asyncio.sleep(1) # Chờ động cơ quay và chuyển trạng thái

            self._last_command_acks.pop(mavutil.mavlink.MAV_CMD_NAV_TAKEOFF, None)
            self._mavconn.mav.command_long_send(
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
                0, 0, 0, 0, 0, 0, 0, altitude,
            )

            ack = await self._wait_command_ack(mavutil.mavlink.MAV_CMD_NAV_TAKEOFF)
            if ack:
                self._telemetry.connection_state = ConnectionState.FLYING
                self._notify_telemetry()
                logger.info(f"Taking off to {altitude}m")
            return ack

        except Exception as e:
            logger.error(f"Takeoff error: {e}")
            return False

    async def land(self) -> bool:
        return await self.set_mode(FlightMode.LAND)

    async def return_to_launch(self) -> bool:
        return await self.set_mode(FlightMode.RTL)

    # --- Movement ---

    async def goto(self, lat: float, lon: float, alt: float) -> bool:
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            await self.set_mode(FlightMode.GUIDED)

            self._mavconn.mav.set_position_target_global_int_send(
                0,
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
                0b0000111111111000,
                int(lat * 1e7),
                int(lon * 1e7),
                alt,
                0, 0, 0,
                0, 0, 0,
                0, 0,
            )
            logger.info(f"Going to ({lat:.6f}, {lon:.6f}) at {alt}m")
            return True

        except Exception as e:
            logger.error(f"Goto error: {e}")
            return False

    async def move_relative(self, forward: float, right: float, down: float, yaw: float = 0) -> bool:
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            heading_rad = math.radians(self._telemetry.yaw)
            north = forward * math.cos(heading_rad) - right * math.sin(heading_rad)
            east = forward * math.sin(heading_rad) + right * math.cos(heading_rad)

            self._mavconn.mav.set_position_target_local_ned_send(
                0,
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_FRAME_BODY_OFFSET_NED,
                0b0000111111111000,
                north, east, down,
                0, 0, 0,
                0, 0, 0,
                math.radians(yaw), 0,
            )
            return True

        except Exception as e:
            logger.error(f"Move relative error: {e}")
            return False

    async def set_velocity(self, vx: float, vy: float, vz: float, yaw_rate: float = 0) -> bool:
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            self._mavconn.mav.set_position_target_local_ned_send(
                0,
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_FRAME_BODY_OFFSET_NED,
                0b0000111111000111,
                0, 0, 0,
                vx, vy, vz,
                0, 0, 0,
                0, math.radians(yaw_rate),
            )
            return True

        except Exception as e:
            logger.error(f"Set velocity error: {e}")
            return False

    # --- Flight Mode ---

    async def set_mode(self, mode: FlightMode) -> bool:
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            mode_id = _ARDUPILOT_MODES.get(mode)
            if mode_id is None:
                logger.warning(f"Unsupported mode: {mode}")
                return False

            self._mavconn.mav.set_mode_send(
                self._mavconn.target_system,
                mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
                mode_id,
            )

            for _ in range(20):
                if self._telemetry.flight_mode == mode.value:
                    logger.info(f"Mode set to {mode.value}")
                    return True
                await asyncio.sleep(0.1)

            logger.warning(f"Mode change to {mode.value} not confirmed")
            return False

        except Exception as e:
            logger.error(f"Set mode error: {e}")
            return False

    async def get_mode(self) -> FlightMode:
        if not self._mavconn:
            return FlightMode.STABILIZE
        try:
            loop = asyncio.get_event_loop()
            msg = await loop.run_in_executor(
                None,
                lambda: self._mavconn.recv_match(type="HEARTBEAT", blocking=True, timeout=2),
            )
            if msg:
                return _ARDUPILOT_MODE_NAMES.get(msg.custom_mode, FlightMode.STABILIZE)
        except Exception:
            pass
        return FlightMode.STABILIZE

    # --- Telemetry ---

    async def start_telemetry(self, rate_hz: int = 10) -> bool:
        if self._telemetry_task and not self._telemetry_task.done():
            return True
        self._telemetry_task = asyncio.create_task(self._telemetry_loop(rate_hz))
        logger.info(f"Telemetry started at {rate_hz}Hz")
        return True

    async def stop_telemetry(self) -> bool:
        if self._telemetry_task:
            self._telemetry_task.cancel()
            try:
                await self._telemetry_task
            except asyncio.CancelledError:
                pass
            self._telemetry_task = None
            logger.info("Telemetry stopped")
        return True

    async def _telemetry_loop(self, rate_hz: int):
        """Background loop reading MAVLink messages and updating telemetry."""
        interval = 1.0 / rate_hz
        loop = asyncio.get_event_loop()

        while True:
            try:
                # Process all available messages
                while True:
                    msg = await loop.run_in_executor(
                        None,
                        lambda: self._mavconn.recv_match(blocking=False),
                    )

                    if msg is None:
                        break  # No more messages, sleep and wait for next tick

                    msg_type = msg.get_type()
                    self._telemetry.timestamp = time.time()

                    if msg_type == "GLOBAL_POSITION_INT":
                        self._telemetry.latitude = msg.lat / 1e7
                        self._telemetry.longitude = msg.lon / 1e7
                        self._telemetry.altitude = msg.relative_alt / 1000.0
                        self._telemetry.altitude_msl = msg.alt / 1000.0
                        self._telemetry.vx = msg.vx / 100.0
                        self._telemetry.vy = msg.vy / 100.0
                        self._telemetry.vz = msg.vz / 100.0

                    elif msg_type == "ATTITUDE":
                        self._telemetry.roll = math.degrees(msg.roll)
                        self._telemetry.pitch = math.degrees(msg.pitch)
                        self._telemetry.yaw = math.degrees(msg.yaw)

                    elif msg_type == "VFR_HUD":
                        self._telemetry.ground_speed = msg.groundspeed
                        self._telemetry.air_speed = msg.airspeed
                        self._telemetry.altitude = msg.alt

                    elif msg_type == "SYS_STATUS":
                        self._telemetry.battery_voltage = msg.voltage_battery / 1000.0
                        self._telemetry.battery_current = msg.current_battery / 100.0
                        self._telemetry.battery_percent = msg.battery_remaining

                    elif msg_type == "GPS_RAW_INT":
                        self._telemetry.gps_fix = msg.fix_type
                        self._telemetry.gps_satellites = msg.satellites_visible

                    elif msg_type == "HEARTBEAT":
                        from pymavlink import mavutil
                        self._telemetry.armed = (
                            msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED
                        ) != 0
                        mode = _ARDUPILOT_MODE_NAMES.get(msg.custom_mode)
                        if mode:
                            self._telemetry.flight_mode = mode.value

                        if self._telemetry.armed:
                            self._telemetry.connection_state = ConnectionState.ARMED
                        else:
                            self._telemetry.connection_state = ConnectionState.CONNECTED
                            
                    elif msg_type == "COMMAND_ACK":
                        self._last_command_acks[msg.command] = msg.result

                self._notify_telemetry()
                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Telemetry loop error: {e}")
                await asyncio.sleep(0.5)

    # --- Emergency ---

    async def emergency_stop(self) -> bool:
        """Kill motors immediately."""
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            self._last_command_acks.pop(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, None)
            self._mavconn.mav.command_long_send(
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                0, 0, 21196, 0, 0, 0, 0, 0,
            )
            logger.warning("EMERGENCY STOP — motors killed!")
            self._telemetry.armed = False
            self._telemetry.connection_state = ConnectionState.CONNECTED
            self._notify_telemetry()
            return True
        except Exception as e:
            logger.error(f"Emergency stop error: {e}")
            return False

    # --- Helpers ---

    async def _wait_command_ack(self, command_id: int, timeout: float = 5.0) -> bool:
        """Wait for a COMMAND_ACK message."""
        try:
            from pymavlink import mavutil
            
            start_time = time.time()
            while time.time() - start_time < timeout:
                if command_id in self._last_command_acks:
                    result = self._last_command_acks.pop(command_id)
                    if result == mavutil.mavlink.MAV_RESULT_ACCEPTED:
                        return True
                    else:
                        logger.warning(f"Command {command_id} rejected: result={result}")
                        return False
                await asyncio.sleep(0.05)
                
            logger.warning(f"Timeout waiting for ACK for command {command_id}")
            return False
            
        except Exception as e:
            logger.error(f"Wait ACK error: {e}")
            return False
