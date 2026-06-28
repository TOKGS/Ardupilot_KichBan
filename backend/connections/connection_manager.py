"""
DRONEEXE Backend - Connection Manager
Manages connections to drones via WiFi, Serial, and Radio.
"""

from abc import ABC, abstractmethod
from enum import Enum
from dataclasses import dataclass
from typing import Optional
import asyncio

from loguru import logger


class ConnectionType(str, Enum):
    """Supported connection types."""
    UDP = "udp"
    TCP = "tcp"
    SERIAL = "serial"
    WIFI = "wifi"


@dataclass
class ConnectionConfig:
    """Configuration for a drone connection."""
    connection_type: ConnectionType
    host: str = "127.0.0.1"
    port: int = 14550
    serial_port: str = ""       # COM3, /dev/ttyUSB0, etc.
    baud_rate: int = 57600
    timeout: float = 5.0

    def to_connection_string(self) -> str:
        """Convert config to a connection string for handlers."""
        if self.connection_type == ConnectionType.UDP:
            return f"udp:{self.host}:{self.port}"
        elif self.connection_type == ConnectionType.TCP:
            return f"tcp:{self.host}:{self.port}"
        elif self.connection_type == ConnectionType.SERIAL:
            return f"serial:{self.serial_port}:{self.baud_rate}"
        elif self.connection_type == ConnectionType.WIFI:
            return f"wifi:{self.host}"
        return ""

    @staticmethod
    def from_connection_string(conn_str: str) -> "ConnectionConfig":
        """Parse a connection string into a ConnectionConfig."""
        parts = conn_str.split(":")
        conn_type = ConnectionType(parts[0])

        if conn_type == ConnectionType.UDP:
            return ConnectionConfig(
                connection_type=conn_type,
                host=parts[1],
                port=int(parts[2]),
            )
        elif conn_type == ConnectionType.TCP:
            return ConnectionConfig(
                connection_type=conn_type,
                host=parts[1],
                port=int(parts[2]),
            )
        elif conn_type == ConnectionType.SERIAL:
            return ConnectionConfig(
                connection_type=conn_type,
                serial_port=parts[1],
                baud_rate=int(parts[2]) if len(parts) > 2 else 57600,
            )
        elif conn_type == ConnectionType.WIFI:
            return ConnectionConfig(
                connection_type=conn_type,
                host=parts[1],
            )

        raise ValueError(f"Unknown connection type: {parts[0]}")


class BaseConnection(ABC):
    """Abstract base class for drone connections."""

    def __init__(self, config: ConnectionConfig):
        self.config = config
        self._is_open = False

    @property
    def is_open(self) -> bool:
        return self._is_open

    @abstractmethod
    async def open(self) -> bool:
        """Open the connection."""
        ...

    @abstractmethod
    async def close(self) -> bool:
        """Close the connection."""
        ...

    @abstractmethod
    async def send(self, data: bytes) -> bool:
        """Send raw bytes."""
        ...

    @abstractmethod
    async def receive(self, size: int = 4096, timeout: float = 1.0) -> Optional[bytes]:
        """Receive raw bytes."""
        ...


class UDPConnection(BaseConnection):
    """UDP connection for MAVLink over network."""

    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self._transport: Optional[asyncio.DatagramTransport] = None
        self._protocol: Optional[asyncio.DatagramProtocol] = None
        self._recv_queue: asyncio.Queue = asyncio.Queue(maxsize=1000)

    async def open(self) -> bool:
        try:
            loop = asyncio.get_event_loop()

            class _UDPProtocol(asyncio.DatagramProtocol):
                def __init__(self, queue: asyncio.Queue):
                    self.queue = queue

                def datagram_received(self, data: bytes, addr):
                    try:
                        self.queue.put_nowait(data)
                    except asyncio.QueueFull:
                        pass  # Drop oldest if queue full

                def error_received(self, exc):
                    logger.error(f"UDP error: {exc}")

            transport, protocol = await loop.create_datagram_endpoint(
                lambda: _UDPProtocol(self._recv_queue),
                local_addr=(self.config.host, self.config.port),
            )
            self._transport = transport
            self._protocol = protocol
            self._is_open = True
            logger.info(f"UDP connection opened on {self.config.host}:{self.config.port}")
            return True
        except Exception as e:
            logger.error(f"Failed to open UDP connection: {e}")
            return False

    async def close(self) -> bool:
        if self._transport:
            self._transport.close()
            self._transport = None
        self._is_open = False
        logger.info("UDP connection closed")
        return True

    async def send(self, data: bytes) -> bool:
        if not self._transport:
            return False
        try:
            self._transport.sendto(data, (self.config.host, self.config.port))
            return True
        except Exception as e:
            logger.error(f"UDP send error: {e}")
            return False

    async def receive(self, size: int = 4096, timeout: float = 1.0) -> Optional[bytes]:
        try:
            return await asyncio.wait_for(self._recv_queue.get(), timeout=timeout)
        except asyncio.TimeoutError:
            return None


class TCPConnection(BaseConnection):
    """TCP connection for MAVLink over network."""

    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None

    async def open(self) -> bool:
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.config.host, self.config.port),
                timeout=self.config.timeout,
            )
            self._is_open = True
            logger.info(f"TCP connection opened to {self.config.host}:{self.config.port}")
            return True
        except Exception as e:
            logger.error(f"Failed to open TCP connection: {e}")
            return False

    async def close(self) -> bool:
        if self._writer:
            self._writer.close()
            await self._writer.wait_closed()
        self._is_open = False
        logger.info("TCP connection closed")
        return True

    async def send(self, data: bytes) -> bool:
        if not self._writer:
            return False
        try:
            self._writer.write(data)
            await self._writer.drain()
            return True
        except Exception as e:
            logger.error(f"TCP send error: {e}")
            return False

    async def receive(self, size: int = 4096, timeout: float = 1.0) -> Optional[bytes]:
        if not self._reader:
            return None
        try:
            return await asyncio.wait_for(self._reader.read(size), timeout=timeout)
        except asyncio.TimeoutError:
            return None


class SerialConnection(BaseConnection):
    """Serial/COM port connection for radio telemetry or direct USB."""

    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self._serial = None

    async def open(self) -> bool:
        try:
            import serial
            self._serial = serial.Serial(
                port=self.config.serial_port,
                baudrate=self.config.baud_rate,
                timeout=self.config.timeout,
            )
            self._is_open = True
            logger.info(f"Serial connection opened on {self.config.serial_port} @ {self.config.baud_rate}")
            return True
        except Exception as e:
            logger.error(f"Failed to open serial connection: {e}")
            return False

    async def close(self) -> bool:
        if self._serial and self._serial.is_open:
            self._serial.close()
        self._is_open = False
        logger.info("Serial connection closed")
        return True

    async def send(self, data: bytes) -> bool:
        if not self._serial or not self._serial.is_open:
            return False
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._serial.write, data)
            return True
        except Exception as e:
            logger.error(f"Serial send error: {e}")
            return False

    async def receive(self, size: int = 4096, timeout: float = 1.0) -> Optional[bytes]:
        if not self._serial or not self._serial.is_open:
            return None
        try:
            loop = asyncio.get_event_loop()
            data = await loop.run_in_executor(None, self._serial.read, size)
            return data if data else None
        except Exception as e:
            logger.error(f"Serial receive error: {e}")
            return None


class ConnectionManager:
    """
    Factory & manager for drone connections.
    Creates the appropriate connection based on ConnectionConfig.
    """

    def __init__(self):
        self._active_connections: dict[str, BaseConnection] = {}

    def create_connection(self, config: ConnectionConfig) -> BaseConnection:
        """Create a connection instance based on config."""
        if config.connection_type == ConnectionType.UDP:
            return UDPConnection(config)
        elif config.connection_type == ConnectionType.TCP:
            return TCPConnection(config)
        elif config.connection_type in (ConnectionType.SERIAL,):
            return SerialConnection(config)
        elif config.connection_type == ConnectionType.WIFI:
            # WiFi for DJI Tello uses UDP internally
            wifi_config = ConnectionConfig(
                connection_type=ConnectionType.UDP,
                host=config.host,
                port=config.port or 8889,
            )
            return UDPConnection(wifi_config)
        else:
            raise ValueError(f"Unknown connection type: {config.connection_type}")

    async def connect(self, name: str, config: ConnectionConfig) -> BaseConnection:
        """Create and open a named connection."""
        conn = self.create_connection(config)
        if await conn.open():
            self._active_connections[name] = conn
            logger.info(f"Connection '{name}' established")
            return conn
        raise ConnectionError(f"Failed to establish connection '{name}'")

    async def disconnect(self, name: str) -> bool:
        """Close and remove a named connection."""
        if name in self._active_connections:
            await self._active_connections[name].close()
            del self._active_connections[name]
            logger.info(f"Connection '{name}' closed")
            return True
        return False

    async def disconnect_all(self) -> None:
        """Close all active connections."""
        for name in list(self._active_connections.keys()):
            await self.disconnect(name)

    def get_connection(self, name: str) -> Optional[BaseConnection]:
        """Get an active connection by name."""
        return self._active_connections.get(name)

    def list_connections(self) -> list[str]:
        """List all active connection names."""
        return list(self._active_connections.keys())

    @staticmethod
    def list_serial_ports() -> list[dict]:
        """List available serial/COM ports on the system."""
        try:
            import serial.tools.list_ports
            ports = serial.tools.list_ports.comports()
            return [
                {
                    "port": p.device,
                    "description": p.description,
                    "manufacturer": p.manufacturer or "Unknown",
                }
                for p in ports
            ]
        except ImportError:
            logger.warning("pyserial not installed, cannot list serial ports")
            return []
