"""
DRONEEXE Backend - Video Stream Server
Provides MJPEG over HTTP and WebSocket video streaming.
"""

import asyncio
from typing import Optional

from loguru import logger

from ..handlers.base_handler import BaseDroneHandler


class VideoStreamServer:
    """
    Serves video frames from the drone handler as:
    1. MJPEG stream over HTTP (for browser/WPF WebView)
    2. WebSocket binary frames (for C# client)
    """

    def __init__(self, handler: BaseDroneHandler):
        self.handler = handler
        self._streaming = False
        self._frame_task: Optional[asyncio.Task] = None
        self._latest_frame: Optional[bytes] = None
        self._frame_event = asyncio.Event()
        self._fps = 30

    @property
    def is_streaming(self) -> bool:
        return self._streaming

    @property
    def latest_frame(self) -> Optional[bytes]:
        return self._latest_frame

    async def start(self, fps: int = 30) -> bool:
        """Start capturing video frames from the drone."""
        if self._streaming:
            return True

        self._fps = fps
        success = await self.handler.start_video_stream()
        if not success:
            logger.warning("Drone video stream not available")
            return False

        self._streaming = True
        self._frame_task = asyncio.create_task(self._capture_loop())
        logger.info(f"Video stream server started at {fps}fps")
        return True

    async def stop(self) -> bool:
        """Stop capturing video frames."""
        self._streaming = False
        if self._frame_task:
            self._frame_task.cancel()
            try:
                await self._frame_task
            except asyncio.CancelledError:
                pass
            self._frame_task = None

        await self.handler.stop_video_stream()
        logger.info("Video stream server stopped")
        return True

    async def get_frame(self) -> Optional[bytes]:
        """Get the latest JPEG frame. Waits for a new frame if none available."""
        if not self._streaming:
            return None

        if self._latest_frame is None:
            try:
                await asyncio.wait_for(self._frame_event.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                return None

        return self._latest_frame

    async def mjpeg_generator(self):
        """
        Async generator yielding MJPEG frames.
        Use with FastAPI StreamingResponse.
        """
        while self._streaming:
            frame = await self.get_frame()
            if frame:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n"
                    + frame
                    + b"\r\n"
                )
            await asyncio.sleep(1.0 / self._fps)

    async def _capture_loop(self):
        """Background loop capturing frames from drone."""
        interval = 1.0 / self._fps

        while self._streaming:
            try:
                frame = await self.handler.get_video_frame()
                if frame:
                    self._latest_frame = frame
                    self._frame_event.set()
                    self._frame_event.clear()

                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Video capture error: {e}")
                await asyncio.sleep(1)
