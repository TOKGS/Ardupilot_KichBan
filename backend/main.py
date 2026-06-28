"""
DRONEEXE Backend - FastAPI Main Application
REST + WebSocket API for drone control, telemetry, missions, and video.

Run: uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
"""

import asyncio
import json
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from loguru import logger

from .handlers.base_handler import BaseDroneHandler, DroneType, FlightMode, ConnectionState
from .handlers.mavlink_handler import MAVLinkHandler
from .handlers.dji_handler import DJITelloHandler
from .connections import ConnectionManager
from .mission import (
    MissionPlanner,
    MissionExecutor,
    Mission,
    ConnectRequest,
    CommandRequest,
    VelocityRequest,
    GotoRequest,
    MoveRequest,
    MissionCreateRequest,
    StatusResponse,
    Waypoint,
)
from .stream import VideoStreamServer


# --- App State ---

class AppState:
    """Global application state."""
    handler: Optional[BaseDroneHandler] = None
    connection_manager: ConnectionManager = ConnectionManager()
    mission_planner: MissionPlanner = MissionPlanner()
    mission_executor: Optional[MissionExecutor] = None
    video_server: Optional[VideoStreamServer] = None
    telemetry_clients: list[WebSocket] = []


state = AppState()


# --- Lifespan ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("🚁 DRONEEXE Backend starting...")
    yield
    # Cleanup
    if state.handler:
        await state.handler.disconnect()
    logger.info("🚁 DRONEEXE Backend stopped")


# --- App Setup ---

app = FastAPI(
    title="DRONEEXE API",
    description="Drone Control & Mission Planning API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow C# WPF and browser clients
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# CONNECTION ENDPOINTS
# ============================================================

@app.post("/api/connect", response_model=StatusResponse)
async def connect_drone(req: ConnectRequest):
    """Connect to a drone."""
    # Create handler based on drone type
    if req.drone_type in ("ardupilot", "px4"):
        drone_type = DroneType.ARDUPILOT if req.drone_type == "ardupilot" else DroneType.PX4
        state.handler = MAVLinkHandler(drone_type)
    elif req.drone_type == "dji_tello":
        state.handler = DJITelloHandler()
    else:
        raise HTTPException(status_code=400, detail=f"Unknown drone type: {req.drone_type}")

    success = await state.handler.connect(req.connection_string)
    if success:
        state.mission_executor = MissionExecutor(state.handler)
        state.video_server = VideoStreamServer(state.handler)

        # Start telemetry
        await state.handler.start_telemetry()

        # Register telemetry broadcast
        state.handler.on_telemetry(_broadcast_telemetry)

        return StatusResponse(success=True, message=f"Connected to {req.drone_type}")
    else:
        error = state.handler.telemetry.error_message
        return StatusResponse(success=False, message=f"Connection failed: {error}")


@app.post("/api/disconnect", response_model=StatusResponse)
async def disconnect_drone():
    """Disconnect from the drone."""
    if not state.handler:
        return StatusResponse(success=False, message="No drone connected")

    await state.handler.disconnect()
    state.handler = None
    state.mission_executor = None
    state.video_server = None
    return StatusResponse(success=True, message="Disconnected")


@app.get("/api/status")
async def get_status():
    """Get current connection and telemetry status."""
    if not state.handler:
        return {
            "connected": False,
            "drone_type": None,
            "telemetry": None,
        }

    tel = state.handler.telemetry
    return {
        "connected": state.handler.is_connected,
        "drone_type": state.handler.drone_type.value,
        "telemetry": {
            "latitude": tel.latitude,
            "longitude": tel.longitude,
            "altitude": tel.altitude,
            "roll": tel.roll,
            "pitch": tel.pitch,
            "yaw": tel.yaw,
            "ground_speed": tel.ground_speed,
            "battery_voltage": tel.battery_voltage,
            "battery_percent": tel.battery_percent,
            "armed": tel.armed,
            "flight_mode": tel.flight_mode,
            "gps_fix": tel.gps_fix,
            "gps_satellites": tel.gps_satellites,
            "connection_state": tel.connection_state.value,
        },
    }


# ============================================================
# FLIGHT COMMAND ENDPOINTS
# ============================================================

def _require_handler() -> BaseDroneHandler:
    if not state.handler or not state.handler.is_connected:
        raise HTTPException(status_code=400, detail="No drone connected")
    return state.handler


@app.post("/api/command", response_model=StatusResponse)
async def execute_command(req: CommandRequest):
    """Execute a flight command (arm, disarm, takeoff, land, rtl)."""
    handler = _require_handler()

    commands = {
        "arm": handler.arm,
        "disarm": handler.disarm,
        "takeoff": lambda: handler.takeoff(req.params.get("altitude", 2.0)),
        "land": handler.land,
        "rtl": handler.return_to_launch,
        "emergency_stop": handler.emergency_stop,
    }

    func = commands.get(req.command)
    if not func:
        raise HTTPException(status_code=400, detail=f"Unknown command: {req.command}")

    success = await func()
    return StatusResponse(
        success=success,
        message=f"Command '{req.command}' {'succeeded' if success else 'failed'}",
    )


@app.post("/api/goto", response_model=StatusResponse)
async def goto_position(req: GotoRequest):
    """Fly to a GPS coordinate."""
    handler = _require_handler()
    success = await handler.goto(req.lat, req.lon, req.alt)
    return StatusResponse(success=success, message=f"Going to ({req.lat}, {req.lon}) at {req.alt}m")


@app.post("/api/move", response_model=StatusResponse)
async def move_relative(req: MoveRequest):
    """Move relative to current position."""
    handler = _require_handler()
    success = await handler.move_relative(req.forward, req.right, req.down, req.yaw)
    return StatusResponse(success=success)


@app.post("/api/velocity", response_model=StatusResponse)
async def set_velocity(req: VelocityRequest):
    """Set velocity (for real-time control)."""
    handler = _require_handler()
    success = await handler.set_velocity(req.vx, req.vy, req.vz, req.yaw_rate)
    return StatusResponse(success=success)


@app.post("/api/mode/{mode}", response_model=StatusResponse)
async def set_flight_mode(mode: str):
    """Set flight mode."""
    handler = _require_handler()
    try:
        flight_mode = FlightMode(mode.upper())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown mode: {mode}")

    success = await handler.set_mode(flight_mode)
    return StatusResponse(success=success, message=f"Mode set to {mode}")


# ============================================================
# MISSION ENDPOINTS
# ============================================================

@app.get("/api/missions")
async def list_missions():
    """List all saved missions."""
    missions = state.mission_planner.list_missions()
    return [
        {
            "id": m.id,
            "name": m.name,
            "description": m.description,
            "waypoint_count": len(m.waypoints),
            "state": m.state.value,
            "created_at": m.created_at,
            "updated_at": m.updated_at,
        }
        for m in missions
    ]


@app.get("/api/missions/{mission_id}")
async def get_mission(mission_id: str):
    """Get a mission with all waypoints."""
    mission = state.mission_planner.get_mission(mission_id)
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    return mission.model_dump()


@app.post("/api/missions", response_model=StatusResponse)
async def create_mission(req: MissionCreateRequest):
    """Create a new mission."""
    mission = state.mission_planner.create_mission(
        name=req.name,
        description=req.description,
        default_altitude=req.default_altitude,
        default_speed=req.default_speed,
        return_to_launch=req.return_to_launch,
    )
    # Add waypoints if provided
    for wp in req.waypoints:
        mission.add_waypoint(wp.lat, wp.lon, wp.alt, speed=wp.speed)
    state.mission_planner.update_mission(mission)

    return StatusResponse(success=True, message=f"Mission created", data={"id": mission.id})


@app.delete("/api/missions/{mission_id}", response_model=StatusResponse)
async def delete_mission(mission_id: str):
    """Delete a mission."""
    success = state.mission_planner.delete_mission(mission_id)
    if not success:
        raise HTTPException(status_code=404, detail="Mission not found")
    return StatusResponse(success=True, message="Mission deleted")


@app.post("/api/missions/{mission_id}/waypoints", response_model=StatusResponse)
async def add_waypoint(mission_id: str, wp: Waypoint):
    """Add a waypoint to a mission."""
    result = state.mission_planner.add_waypoint(mission_id, wp.lat, wp.lon, wp.alt, speed=wp.speed)
    if not result:
        raise HTTPException(status_code=404, detail="Mission not found")
    return StatusResponse(success=True, message="Waypoint added", data={"id": result.id})


@app.delete("/api/missions/{mission_id}/waypoints/{waypoint_id}", response_model=StatusResponse)
async def remove_waypoint(mission_id: str, waypoint_id: str):
    """Remove a waypoint from a mission."""
    success = state.mission_planner.remove_waypoint(mission_id, waypoint_id)
    if not success:
        raise HTTPException(status_code=404, detail="Mission or waypoint not found")
    return StatusResponse(success=True, message="Waypoint removed")


@app.post("/api/missions/{mission_id}/execute", response_model=StatusResponse)
async def execute_mission(mission_id: str):
    """Start executing a mission."""
    handler = _require_handler()
    mission = state.mission_planner.get_mission(mission_id)
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    if not state.mission_executor:
        state.mission_executor = MissionExecutor(handler)

    success = await state.mission_executor.start(mission)
    return StatusResponse(success=success, message="Mission started" if success else "Failed to start mission")


@app.post("/api/missions/pause", response_model=StatusResponse)
async def pause_mission():
    """Pause the running mission."""
    if not state.mission_executor:
        return StatusResponse(success=False, message="No mission executor")
    success = await state.mission_executor.pause()
    return StatusResponse(success=success)


@app.post("/api/missions/resume", response_model=StatusResponse)
async def resume_mission():
    """Resume a paused mission."""
    if not state.mission_executor:
        return StatusResponse(success=False, message="No mission executor")
    success = await state.mission_executor.resume()
    return StatusResponse(success=success)


@app.post("/api/missions/abort", response_model=StatusResponse)
async def abort_mission():
    """Abort the running mission."""
    if not state.mission_executor:
        return StatusResponse(success=False, message="No mission executor")
    success = await state.mission_executor.abort()
    return StatusResponse(success=success)


# ============================================================
# VIDEO STREAM ENDPOINTS
# ============================================================

@app.get("/api/video/stream")
async def video_stream():
    """MJPEG video stream endpoint."""
    if not state.video_server:
        raise HTTPException(status_code=400, detail="No video server available")

    if not state.video_server.is_streaming:
        await state.video_server.start()

    return StreamingResponse(
        state.video_server.mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.post("/api/video/start", response_model=StatusResponse)
async def start_video():
    """Start video stream."""
    if not state.video_server:
        return StatusResponse(success=False, message="No video server")
    success = await state.video_server.start()
    return StatusResponse(success=success)


@app.post("/api/video/stop", response_model=StatusResponse)
async def stop_video():
    """Stop video stream."""
    if not state.video_server:
        return StatusResponse(success=False, message="No video server")
    success = await state.video_server.stop()
    return StatusResponse(success=success)


# ============================================================
# WEBSOCKET - REAL-TIME TELEMETRY
# ============================================================

@app.websocket("/ws/telemetry")
async def telemetry_websocket(websocket: WebSocket):
    """
    WebSocket endpoint for real-time telemetry.
    Sends telemetry data as JSON at ~10Hz.
    """
    await websocket.accept()
    state.telemetry_clients.append(websocket)
    logger.info(f"Telemetry WebSocket client connected ({len(state.telemetry_clients)} total)")

    try:
        while True:
            # Keep connection alive, handle any incoming commands
            data = await websocket.receive_text()
            # Client can send commands via WebSocket too
            try:
                cmd = json.loads(data)
                if cmd.get("type") == "velocity" and state.handler:
                    await state.handler.set_velocity(
                        cmd.get("vx", 0),
                        cmd.get("vy", 0),
                        cmd.get("vz", 0),
                        cmd.get("yaw_rate", 0),
                    )
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        state.telemetry_clients.remove(websocket)
        logger.info(f"Telemetry WebSocket client disconnected ({len(state.telemetry_clients)} remaining)")


def _broadcast_telemetry(telemetry):
    """Broadcast telemetry to all WebSocket clients."""
    if not state.telemetry_clients:
        return

    data = json.dumps({
        "type": "telemetry",
        "data": {
            "timestamp": telemetry.timestamp,
            "latitude": telemetry.latitude,
            "longitude": telemetry.longitude,
            "altitude": telemetry.altitude,
            "roll": telemetry.roll,
            "pitch": telemetry.pitch,
            "yaw": telemetry.yaw,
            "ground_speed": telemetry.ground_speed,
            "battery_voltage": telemetry.battery_voltage,
            "battery_percent": telemetry.battery_percent,
            "battery_current": telemetry.battery_current,
            "armed": telemetry.armed,
            "flight_mode": telemetry.flight_mode,
            "gps_fix": telemetry.gps_fix,
            "gps_satellites": telemetry.gps_satellites,
            "connection_state": telemetry.connection_state.value,
            "vx": telemetry.vx,
            "vy": telemetry.vy,
            "vz": telemetry.vz,
        },
    })

    # Schedule broadcast (non-blocking)
    for client in state.telemetry_clients[:]:
        try:
            asyncio.create_task(client.send_text(data))
        except Exception:
            state.telemetry_clients.remove(client)


# ============================================================
# UTILITY ENDPOINTS
# ============================================================

@app.get("/api/serial-ports")
async def list_serial_ports():
    """List available serial/COM ports."""
    return state.connection_manager.list_serial_ports()


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "version": "1.0.0"}
