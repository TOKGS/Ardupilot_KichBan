"""
DRONEEXE Backend - Mission Models
Pydantic models for waypoints, missions, and mission state.
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
import time
import uuid


class WaypointAction(str, Enum):
    """Actions to perform at a waypoint."""
    NONE = "none"
    HOVER = "hover"          # Hold position for duration
    TAKE_PHOTO = "take_photo"
    START_VIDEO = "start_video"
    STOP_VIDEO = "stop_video"
    YAW_TO = "yaw_to"       # Rotate to heading


class Waypoint(BaseModel):
    """A single waypoint in a mission."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    seq: int = 0             # Sequence number in mission
    lat: float               # Latitude
    lon: float               # Longitude
    alt: float = 10.0        # Altitude (meters, relative)
    speed: float = 5.0       # Speed to this waypoint (m/s)
    hold_time: float = 0.0   # Seconds to hold at waypoint
    acceptance_radius: float = 2.0  # Meters — considered "arrived" within this radius
    action: WaypointAction = WaypointAction.NONE
    action_param: float = 0.0  # Parameter for action (e.g., yaw angle)


class MissionState(str, Enum):
    """Current state of a mission."""
    IDLE = "idle"
    UPLOADING = "uploading"
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    ABORTED = "aborted"
    ERROR = "error"


class Mission(BaseModel):
    """A complete mission with metadata and waypoints."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "Untitled Mission"
    description: str = ""
    waypoints: list[Waypoint] = Field(default_factory=list)
    state: MissionState = MissionState.IDLE
    current_waypoint_index: int = 0
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)

    # Flight parameters
    default_altitude: float = 10.0     # meters
    default_speed: float = 5.0         # m/s
    return_to_launch: bool = True      # RTL after mission
    auto_takeoff: bool = True          # Auto takeoff at start

    def add_waypoint(self, lat: float, lon: float, alt: Optional[float] = None, **kwargs) -> Waypoint:
        """Add a waypoint to the mission."""
        wp = Waypoint(
            lat=lat,
            lon=lon,
            alt=alt or self.default_altitude,
            speed=kwargs.get("speed", self.default_speed),
            seq=len(self.waypoints),
            **{k: v for k, v in kwargs.items() if k != "speed"},
        )
        self.waypoints.append(wp)
        self.updated_at = time.time()
        return wp

    def remove_waypoint(self, waypoint_id: str) -> bool:
        """Remove a waypoint by ID."""
        for i, wp in enumerate(self.waypoints):
            if wp.id == waypoint_id:
                self.waypoints.pop(i)
                # Re-sequence
                for j, w in enumerate(self.waypoints):
                    w.seq = j
                self.updated_at = time.time()
                return True
        return False

    def reorder_waypoints(self, waypoint_ids: list[str]) -> bool:
        """Reorder waypoints by a list of IDs."""
        id_to_wp = {wp.id: wp for wp in self.waypoints}
        try:
            self.waypoints = [id_to_wp[wid] for wid in waypoint_ids]
            for i, wp in enumerate(self.waypoints):
                wp.seq = i
            self.updated_at = time.time()
            return True
        except KeyError:
            return False

    def to_mavlink_waypoints(self) -> list[dict]:
        """Convert to format expected by MAVLink handler."""
        return [
            {
                "lat": wp.lat,
                "lon": wp.lon,
                "alt": wp.alt,
                "speed": wp.speed,
                "hold_time": wp.hold_time,
                "acceptance_radius": wp.acceptance_radius,
            }
            for wp in self.waypoints
        ]


# --- API Request/Response Models ---

class ConnectRequest(BaseModel):
    """Request to connect to a drone."""
    drone_type: str          # "ardupilot", "px4", "dji_tello"
    connection_string: str   # "udp:127.0.0.1:14550", "wifi:192.168.10.1"


class CommandRequest(BaseModel):
    """Request to execute a flight command."""
    command: str             # "takeoff", "land", "arm", etc.
    params: dict = Field(default_factory=dict)


class VelocityRequest(BaseModel):
    """Request to set velocity."""
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0
    yaw_rate: float = 0.0


class GotoRequest(BaseModel):
    """Request to go to a GPS coordinate."""
    lat: float
    lon: float
    alt: float = 10.0


class MoveRequest(BaseModel):
    """Request for relative movement."""
    forward: float = 0.0
    right: float = 0.0
    down: float = 0.0
    yaw: float = 0.0


class MissionCreateRequest(BaseModel):
    """Request to create a new mission."""
    name: str = "Untitled Mission"
    description: str = ""
    default_altitude: float = 10.0
    default_speed: float = 5.0
    return_to_launch: bool = True
    waypoints: list[Waypoint] = Field(default_factory=list)


class StatusResponse(BaseModel):
    """Generic status response."""
    success: bool
    message: str = ""
    data: Optional[dict] = None
