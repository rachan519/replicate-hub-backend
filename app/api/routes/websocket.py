from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from sqlalchemy.orm import Session
from uuid import UUID
import json
import asyncio
from typing import Dict

from app.db.base import get_db
from app.db.models import TemplateRun
from app.utils.websocket_manager import WebSocketManager

router = APIRouter()
manager = WebSocketManager()


@router.websocket("/runs/{run_id}/logs")
async def websocket_run_logs(websocket: WebSocket, run_id: UUID):
    """WebSocket endpoint for real-time run logs"""
    await manager.connect(websocket, str(run_id))
    
    try:
        while True:
            # Keep connection alive and handle incoming messages
            data = await websocket.receive_text()
            message = json.loads(data)
            
            # Handle different message types if needed
            if message.get("type") == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
                
    except WebSocketDisconnect:
        manager.disconnect(websocket, str(run_id))
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket, str(run_id))