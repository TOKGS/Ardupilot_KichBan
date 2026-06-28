"""
DRONEEXE Backend - Mission Planner
Create, save, load, and manage missions.
"""

import json
import os
from pathlib import Path
from typing import Optional

from loguru import logger

from .mission_models import Mission, Waypoint, MissionState


# Default directory for saving missions
MISSIONS_DIR = Path(__file__).parent.parent.parent / "missions"


class MissionPlanner:
    """
    Manages mission creation, storage, and retrieval.
    Missions are stored as JSON files.
    """

    def __init__(self, missions_dir: Optional[Path] = None):
        self.missions_dir = missions_dir or MISSIONS_DIR
        self.missions_dir.mkdir(parents=True, exist_ok=True)
        self._missions: dict[str, Mission] = {}
        self._active_mission_id: Optional[str] = None

        # Load saved missions
        self._load_all()

    def _load_all(self):
        """Load all saved missions from disk."""
        for file in self.missions_dir.glob("*.json"):
            try:
                with open(file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                mission = Mission(**data)
                self._missions[mission.id] = mission
                logger.debug(f"Loaded mission: {mission.name} ({mission.id})")
            except Exception as e:
                logger.warning(f"Failed to load mission {file}: {e}")

        logger.info(f"Loaded {len(self._missions)} missions from {self.missions_dir}")

    # --- CRUD ---

    def create_mission(
        self,
        name: str = "Untitled Mission",
        description: str = "",
        default_altitude: float = 10.0,
        default_speed: float = 5.0,
        return_to_launch: bool = True,
    ) -> Mission:
        """Create a new mission."""
        mission = Mission(
            name=name,
            description=description,
            default_altitude=default_altitude,
            default_speed=default_speed,
            return_to_launch=return_to_launch,
        )
        self._missions[mission.id] = mission
        self._save(mission)
        logger.info(f"Created mission: {name} ({mission.id})")
        return mission

    def get_mission(self, mission_id: str) -> Optional[Mission]:
        """Get a mission by ID."""
        return self._missions.get(mission_id)

    def list_missions(self) -> list[Mission]:
        """List all missions."""
        return sorted(self._missions.values(), key=lambda m: m.updated_at, reverse=True)

    def update_mission(self, mission: Mission) -> bool:
        """Update a mission (save changes)."""
        if mission.id not in self._missions:
            return False
        import time
        mission.updated_at = time.time()
        self._missions[mission.id] = mission
        self._save(mission)
        return True

    def delete_mission(self, mission_id: str) -> bool:
        """Delete a mission."""
        if mission_id not in self._missions:
            return False
        del self._missions[mission_id]
        filepath = self.missions_dir / f"{mission_id}.json"
        if filepath.exists():
            filepath.unlink()
        logger.info(f"Deleted mission: {mission_id}")
        return True

    # --- Waypoint Management ---

    def add_waypoint(self, mission_id: str, lat: float, lon: float, alt: Optional[float] = None, **kwargs) -> Optional[Waypoint]:
        """Add a waypoint to a mission."""
        mission = self.get_mission(mission_id)
        if not mission:
            return None
        wp = mission.add_waypoint(lat, lon, alt, **kwargs)
        self._save(mission)
        return wp

    def remove_waypoint(self, mission_id: str, waypoint_id: str) -> bool:
        """Remove a waypoint from a mission."""
        mission = self.get_mission(mission_id)
        if not mission:
            return False
        result = mission.remove_waypoint(waypoint_id)
        if result:
            self._save(mission)
        return result

    def reorder_waypoints(self, mission_id: str, waypoint_ids: list[str]) -> bool:
        """Reorder waypoints in a mission."""
        mission = self.get_mission(mission_id)
        if not mission:
            return False
        result = mission.reorder_waypoints(waypoint_ids)
        if result:
            self._save(mission)
        return result

    # --- Active Mission ---

    def set_active(self, mission_id: str) -> bool:
        """Set the active mission."""
        if mission_id not in self._missions:
            return False
        self._active_mission_id = mission_id
        return True

    @property
    def active_mission(self) -> Optional[Mission]:
        """Get the currently active mission."""
        if self._active_mission_id:
            return self._missions.get(self._active_mission_id)
        return None

    # --- Import/Export ---

    def export_mission(self, mission_id: str) -> Optional[str]:
        """Export a mission as JSON string."""
        mission = self.get_mission(mission_id)
        if not mission:
            return None
        return mission.model_dump_json(indent=2)

    def import_mission(self, json_str: str) -> Optional[Mission]:
        """Import a mission from JSON string."""
        try:
            mission = Mission.model_validate_json(json_str)
            self._missions[mission.id] = mission
            self._save(mission)
            logger.info(f"Imported mission: {mission.name} ({mission.id})")
            return mission
        except Exception as e:
            logger.error(f"Failed to import mission: {e}")
            return None

    # --- Persistence ---

    def _save(self, mission: Mission):
        """Save a mission to disk as JSON."""
        filepath = self.missions_dir / f"{mission.id}.json"
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(mission.model_dump_json(indent=2))
        except Exception as e:
            logger.error(f"Failed to save mission {mission.id}: {e}")
