"""WebSocket connection manager for broadcasting real-time updates to the dashboard."""
import asyncio
import json
from typing import Any, Dict, List, Set

from fastapi import WebSocket
from utils.logger import logger


class ConnectionManager:
    """Manages WebSocket client connections and broadcasts."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.active_connections.add(websocket)
        logger.info(f"WebSocket client connected. Total: {len(self.active_connections)}")

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self.active_connections.discard(websocket)
        logger.info(f"WebSocket client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message_type: str, data: Any) -> None:
        """Broadcast a message to all connected clients."""
        message = json.dumps({
            "type": message_type,
            "data": data,
            "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
        }, default=str)
        dead = []
        for connection in list(self.active_connections):
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.warning(f"Broadcast failed to a client: {e}")
                dead.append(connection)
        for connection in dead:
            await self.disconnect(connection)

    async def broadcast_to(self, websocket: WebSocket, message_type: str, data: Any) -> None:
        """Send a message to a single client."""
        message = json.dumps({
            "type": message_type,
            "data": data,
        }, default=str)
        try:
            await websocket.send_text(message)
        except Exception as e:
            logger.warning(f"Send failed to a client: {e}")


# Singleton
manager = ConnectionManager()
