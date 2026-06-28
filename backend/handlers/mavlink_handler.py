"""
DRONEEXE Backend - MAVLink Handler
Handles communication with ArduPilot/PX4 drones via MAVLink protocol.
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
        self._video_task: Optional[asyncio.Task] = None
        self._latest_frame: Optional[bytes] = None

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
                # pymavlink uses the serial port directly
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

        # Request all data streams at 10Hz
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

            self._mavconn.mav.command_long_send(
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                0,    # confirmation
                1,    # arm
                0, 0, 0, 0, 0, 0,
            )

            # Wait for ACK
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

            self._mavconn.mav.command_long_send(
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                0,
                0,    # disarm
                0, 0, 0, 0, 0, 0,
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

            # Switch to GUIDED mode first
            await self.set_mode(FlightMode.GUIDED)

            # Arm if not armed
            if not self._telemetry.armed:
                if not await self.arm():
                    return False

            self._mavconn.mav.command_long_send(
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
                0,
                0, 0, 0, 0, 0, 0,
                altitude,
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

            # Ensure GUIDED mode
            await self.set_mode(FlightMode.GUIDED)

            self._mavconn.mav.set_position_target_global_int_send(
                0,  # time_boot_ms
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
                0b0000111111111000,  # type_mask (only positions)
                int(lat * 1e7),
                int(lon * 1e7),
                alt,
                0, 0, 0,    # velocity
                0, 0, 0,    # acceleration
                0, 0,        # yaw, yaw_rate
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

            # Convert body-frame offsets to NED using current heading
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
                0b0000111111000111,  # type_mask (only velocity)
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

            # Wait for mode change confirmation
            loop = asyncio.get_event_loop()
            for _ in range(10):
                msg = await loop.run_in_executor(
                    None,
                    lambda: self._mavconn.recv_match(type="HEARTBEAT", blocking=True, timeout=1),
                )
                if msg and msg.custom_mode == mode_id:
                    self._telemetry.flight_mode = mode.value
                    self._notify_telemetry()
                    logger.info(f"Mode set to {mode.value}")
                    return True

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
            return True  # Already running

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
                msg = await loop.run_in_executor(
                    None,
                    lambda: self._mavconn.recv_match(blocking=True, timeout=0.1),
                )

                if msg is None:
                    await asyncio.sleep(0.01)
                    continue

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

                self._notify_telemetry()
                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Telemetry loop error: {e}")
                await asyncio.sleep(0.5)

    # --- Video ---

    async def start_video_stream(self) -> bool:
        # MAVLink video is typically via separate RTSP/UDP stream
        # This is a placeholder — actual implementation depends on camera setup
        logger.warning("MAVLink video stream not implemented yet (depends on camera setup)")
        return False

    async def stop_video_stream(self) -> bool:
        return True

    async def get_video_frame(self) -> Optional[bytes]:
        return self._latest_frame

    # --- Mission ---

    async def upload_mission(self, waypoints: list[dict]) -> bool:
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil, mavwp

            wp_loader = mavwp.MAVWPLoader()

            # Add home position (first waypoint)
            wp_loader.add(
                mavutil.mavlink.MAVLink_mission_item_message(
                    self._mavconn.target_system,
                    self._mavconn.target_component,
                    0,  # seq
                    mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT,
                    mavutil.mavlink.MAV_CMD_NAV_WAYPOINT,
                    0, 0,  # current, autocontinue
                    0, 0, 0, 0,  # params
                    self._telemetry.latitude,
                    self._telemetry.longitude,
                    0,
                )
            )

            # Add waypoints
            for i, wp in enumerate(waypoints, 1):
                wp_loader.add(
                    mavutil.mavlink.MAVLink_mission_item_message(
                        self._mavconn.target_system,
                        self._mavconn.target_component,
                        i,  # seq
                        mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT,
                        mavutil.mavlink.MAV_CMD_NAV_WAYPOINT,
                        0, 1,  # current=0, autocontinue=1
                        0,     # hold time
                        wp.get("acceptance_radius", 2.0),
                        0, 0,
                        wp["lat"],
                        wp["lon"],
                        wp.get("alt", 10.0),
                    )
                )

            # Send mission count
            self._mavconn.waypoint_count_send(wp_loader.count())

            loop = asyncio.get_event_loop()

            # Send each waypoint when requested
            for i in range(wp_loader.count()):
                msg = await loop.run_in_executor(
                    None,
                    lambda: self._mavconn.recv_match(
                        type=["MISSION_REQUEST", "MISSION_REQUEST_INT"],
                        blocking=True,
                        timeout=5,
                    ),
                )
                if msg is None:
                    logger.error(f"Mission upload timeout at waypoint {i}")
                    return False

                self._mavconn.mav.send(wp_loader.wp(msg.seq))

            # Wait for mission ACK
            msg = await loop.run_in_executor(
                None,
                lambda: self._mavconn.recv_match(
                    type="MISSION_ACK", blocking=True, timeout=5
                ),
            )
            if msg and msg.type == mavutil.mavlink.MAV_MISSION_ACCEPTED:
                logger.info(f"Mission uploaded: {len(waypoints)} waypoints")
                return True

            logger.error(f"Mission upload rejected: {msg}")
            return False

        except Exception as e:
            logger.error(f"Mission upload error: {e}")
            return False

    async def start_mission(self) -> bool:
        return await self.set_mode(FlightMode.AUTO)

    async def pause_mission(self) -> bool:
        return await self.set_mode(FlightMode.GUIDED)

    async def resume_mission(self) -> bool:
        return await self.set_mode(FlightMode.AUTO)

    async def clear_mission(self) -> bool:
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            self._mavconn.mav.mission_clear_all_send(
                self._mavconn.target_system,
                self._mavconn.target_component,
            )

            loop = asyncio.get_event_loop()
            msg = await loop.run_in_executor(
                None,
                lambda: self._mavconn.recv_match(
                    type="MISSION_ACK", blocking=True, timeout=5
                ),
            )
            if msg and msg.type == mavutil.mavlink.MAV_MISSION_ACCEPTED:
                logger.info("Mission cleared")
                return True
            return False

        except Exception as e:
            logger.error(f"Clear mission error: {e}")
            return False

    # --- Emergency ---

    async def emergency_stop(self) -> bool:
        """Kill motors immediately."""
        if not self._mavconn:
            return False
        try:
            from pymavlink import mavutil

            self._mavconn.mav.command_long_send(
                self._mavconn.target_system,
                self._mavconn.target_component,
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                0,
                0,      # disarm
                21196,  # force disarm magic number
                0, 0, 0, 0, 0,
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
        loop = asyncio.get_event_loop()
        try:
            from pymavlink import mavutil

            msg = await loop.run_in_executor(
                None,
                lambda: self._mavconn.recv_match(
                    type="COMMAND_ACK", blocking=True, timeout=timeout
                ),
            )
            if msg and msg.command == command_id:
                if msg.result == mavutil.mavlink.MAV_RESULT_ACCEPTED:
                    return True
                logger.warning(f"Command {command_id} rejected: result={msg.result}")
            return False
        except Exception:
            return False
