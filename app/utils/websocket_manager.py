from typing import Dict, List
from fastapi import WebSocket
import json
import asyncio


class WebSocketManager:
    """Manager for WebSocket connections"""
    
    def __init__(self):
        # Store active connections by room (run_id)
        self.active_connections: Dict[str, List[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, room_id: str):
        """Accept WebSocket connection and add to room"""
        await websocket.accept()
        
        if room_id not in self.active_connections:
            self.active_connections[room_id] = []
        
        self.active_connections[room_id].append(websocket)
        
        # Send welcome message
        await websocket.send_text(json.dumps({
            "type": "connected",
            "room_id": room_id,
            "message": "Connected to log stream"
        }))
    
    def disconnect(self, websocket: WebSocket, room_id: str):
        """Remove WebSocket connection from room"""
        if room_id in self.active_connections:
            if websocket in self.active_connections[room_id]:
                self.active_connections[room_id].remove(websocket)
            
            # Clean up empty rooms
            if not self.active_connections[room_id]:
                del self.active_connections[room_id]
    
    async def send_personal_message(self, message: str, websocket: WebSocket):
        """Send message to specific WebSocket"""
        try:
            await websocket.send_text(message)
        except:
            # Connection might be closed
            pass
    
    async def broadcast_to_room(self, room_id: str, message: Dict):
        """Broadcast message to all connections in a room"""
        if room_id not in self.active_connections:
            return
        
        message_text = json.dumps(message)
        
        # Send to all connections in the room
        connections_to_remove = []
        
        for websocket in self.active_connections[room_id]:
            try:
                await websocket.send_text(message_text)
            except:
                # Connection is closed, mark for removal
                connections_to_remove.append(websocket)
        
        # Remove closed connections
        for websocket in connections_to_remove:
            self.active_connections[room_id].remove(websocket)
        
        # Clean up empty rooms
        if not self.active_connections[room_id]:
            del self.active_connections[room_id]
    
    async def broadcast_to_all(self, message: Dict):
        """Broadcast message to all active connections"""
        message_text = json.dumps(message)
        
        for room_id in list(self.active_connections.keys()):
            await self.broadcast_to_room(room_id, message)
    
    def get_room_count(self, room_id: str) -> int:
        """Get number of connections in a room"""
        return len(self.active_connections.get(room_id, []))
    
    def get_total_connections(self) -> int:
        """Get total number of active connections"""
        return sum(len(connections) for connections in self.active_connections.values())


# Global instance
websocket_manager = WebSocketManager()