"""
DRONEEXE Backend - Mission Executor
Executes missions by sending waypoints to the drone handler.
"""

import asyncio
import math
from typing import Optional, Callable

from loguru import logger

from .mission_models import Mission, MissionState, WaypointAction
from ..handlers.base_handler import BaseDroneHandler, FlightMode


class MissionExecutor:
    """
    Executes a mission by commanding the drone handler
    to fly through waypoints sequentially.
    """

    def __init__(self, handler: BaseDroneHandler):
        self.handler = handler
        self._mission: Optional[Mission] = None
        self._task: Optional[asyncio.Task] = None
        self._paused = False
        self._aborted = False
        self._on_progress: Optional[Callable] = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def current_mission(self) -> Optional[Mission]:
        return self._mission

    def on_progress(self, callback: Callable[[Mission, int, str], None]):
        """
        Register progress callback.
        callback(mission, waypoint_index, status_message)
        """
        self._on_progress = callback

    async def start(self, mission: Mission) -> bool:
        """Start executing a mission."""
        if self.is_running:
            logger.warning("A mission is already running")
            return False

        if not mission.waypoints:
            logger.error("Mission has no waypoints")
            return False

        self._mission = mission
        self._paused = False
        self._aborted = False
        self._mission.state = MissionState.RUNNING
        self._mission.current_waypoint_index = 0

        # Try native mission upload first (ArduPilot)
        native_upload = await self.handler.upload_mission(
            mission.to_mavlink_waypoints()
        )

        if native_upload:
            # Use native AUTO mode
            logger.info("Using native mission execution (AUTO mode)")
            self._task = asyncio.create_task(self._monitor_native_mission())
        else:
            # Fall back to sequential GUIDED mode
            logger.info("Using sequential GUIDED mode execution")
            self._task = asyncio.create_task(self._execute_sequential())

        return True

    async def pause(self) -> bool:
        """Pause the mission."""
        if not self.is_running:
            return False
        self._paused = True
        await self.handler.pause_mission()
        if self._mission:
            self._mission.state = MissionState.PAUSED
        logger.info("Mission paused")
        return True

    async def resume(self) -> bool:
        """Resume a paused mission."""
        if not self._paused:
            return False
        self._paused = False
        await self.handler.resume_mission()
        if self._mission:
            self._mission.state = MissionState.RUNNING
        logger.info("Mission resumed")
        return True

    async def abort(self) -> bool:
        """Abort the mission and hover in place."""
        self._aborted = True
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        # Switch to LOITER/hover
        await self.handler.set_mode(FlightMode.LOITER)
        if self._mission:
            self._mission.state = MissionState.ABORTED
        logger.info("Mission aborted")
        return True

    async def _execute_sequential(self):
        """Execute waypoints one by one in GUIDED mode (for Tello / fallback)."""
        mission = self._mission
        if not mission:
            return

        try:
            # Auto takeoff
            if mission.auto_takeoff:
                self._notify("Taking off...", 0)
                await self.handler.takeoff(mission.default_altitude)
                await asyncio.sleep(5)  # Wait for takeoff to complete

            for i, wp in enumerate(mission.waypoints):
                if self._aborted:
                    break

                while self._paused:
                    await asyncio.sleep(0.5)

                mission.current_waypoint_index = i
                self._notify(f"Flying to waypoint {i + 1}/{len(mission.waypoints)}", i)

                # Go to waypoint
                success = await self.handler.goto(wp.lat, wp.lon, wp.alt)
                if not success:
                    # For Tello (no GPS), use relative movement
                    logger.warning(f"GPS goto failed for waypoint {i+1}, skipping")
                    continue

                # Wait until we reach the waypoint
                await self._wait_arrival(wp.lat, wp.lon, wp.alt, wp.acceptance_radius)

                # Hold at waypoint
                if wp.hold_time > 0:
                    self._notify(f"Holding at waypoint {i + 1} for {wp.hold_time}s", i)
                    await asyncio.sleep(wp.hold_time)

                # Execute waypoint action
                await self._execute_action(wp.action, wp.action_param)

            # Mission complete
            if not self._aborted:
                if mission.return_to_launch:
                    self._notify("Returning to launch", len(mission.waypoints))
                    await self.handler.return_to_launch()
                mission.state = MissionState.COMPLETED
                self._notify("Mission completed!", len(mission.waypoints))
                logger.info("Mission completed")

        except asyncio.CancelledError:
            logger.info("Mission execution cancelled")
            raise
        except Exception as e:
            logger.error(f"Mission execution error: {e}")
            if mission:
                mission.state = MissionState.ERROR

    async def _monitor_native_mission(self):
        """Monitor a native AUTO mode mission."""
        mission = self._mission
        if not mission:
            return

        try:
            # Start AUTO mode
            if mission.auto_takeoff:
                await self.handler.takeoff(mission.default_altitude)
                await asyncio.sleep(5)

            await self.handler.start_mission()

            # Monitor progress via telemetry
            while not self._aborted:
                if self._paused:
                    await asyncio.sleep(0.5)
                    continue

                telemetry = self.handler.telemetry
                if telemetry.flight_mode != FlightMode.AUTO.value:
                    # Mission might have ended
                    if telemetry.flight_mode in (FlightMode.LOITER.value, FlightMode.RTL.value):
                        break

                await asyncio.sleep(1)

            if not self._aborted:
                mission.state = MissionState.COMPLETED
                self._notify("Mission completed!", len(mission.waypoints))
                logger.info("Native mission completed")

        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"Native mission monitor error: {e}")

    async def _wait_arrival(self, target_lat: float, target_lon: float, target_alt: float, radius: float, timeout: float = 120):
        """Wait until drone is within acceptance radius of target."""
        start = asyncio.get_event_loop().time()

        while True:
            if self._aborted:
                return

            tel = self.handler.telemetry
            dist = self._haversine(tel.latitude, tel.longitude, target_lat, target_lon)

            if dist < radius and abs(tel.altitude - target_alt) < radius:
                return

            elapsed = asyncio.get_event_loop().time() - start
            if elapsed > timeout:
                logger.warning(f"Waypoint arrival timeout ({timeout}s)")
                return

            await asyncio.sleep(0.5)

    async def _execute_action(self, action: WaypointAction, param: float):
        """Execute a waypoint action."""
        if action == WaypointAction.NONE:
            return
        elif action == WaypointAction.HOVER:
            await asyncio.sleep(param)
        elif action == WaypointAction.YAW_TO:
            await self.handler.move_relative(0, 0, 0, yaw=param)
            await asyncio.sleep(2)
        # TAKE_PHOTO and video actions would be implemented with camera control
        logger.debug(f"Executed action: {action.value} (param={param})")

    def _notify(self, message: str, wp_index: int):
        """Send progress notification."""
        if self._on_progress and self._mission:
            self._on_progress(self._mission, wp_index, message)

    @staticmethod
    def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance between two GPS coordinates in meters."""
        R = 6371000  # Earth radius in meters
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(math.radians(lat1))
            * math.cos(math.radians(lat2))
            * math.sin(dlon / 2) ** 2
        )
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
