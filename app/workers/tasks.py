import asyncio
from datetime import datetime
from sqlalchemy.orm import Session
from celery import current_task
from uuid import UUID

from app.workers.celery_app import celery_app
from app.db.base import SessionLocal
from app.db.models import TemplateRun, Template, LogEntry, RunStatus, LogLevel
from app.services.provider_service import ProviderService
from app.utils.websocket_manager import WebSocketManager

# Initialize services
provider_service = ProviderService()
websocket_manager = WebSocketManager()


def get_db():
    """Get database session for Celery tasks"""
    db = SessionLocal()
    try:
        return db
    finally:
        pass  # Don't close here, will be closed in task


async def log_message(db: Session, run_id: UUID, level: str, message: str):
    """Add log entry and broadcast via WebSocket"""
    log_entry = LogEntry(
        run_id=run_id,
        level=LogLevel(level),
        message=message
    )
    db.add(log_entry)
    db.commit()
    
    # Broadcast to WebSocket clients
    await websocket_manager.broadcast_to_room(
        str(run_id),
        {
            "type": "log",
            "level": level,
            "message": message,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


async def update_run_status(db: Session, run_id: UUID, status: RunStatus, output=None, error=None):
    """Update run status and broadcast via WebSocket"""
    template_run = db.query(TemplateRun).filter(TemplateRun.id == run_id).first()
    if not template_run:
        return
    
    template_run.status = status
    if output is not None:
        template_run.output = output
    if error is not None:
        template_run.error = error
    if status in [RunStatus.COMPLETED, RunStatus.FAILED]:
        template_run.completed_at = datetime.utcnow()
    
    db.commit()
    
    # Broadcast status update
    await websocket_manager.broadcast_to_room(
        str(run_id),
        {
            "type": "status",
            "status": status.value,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


@celery_app.task(bind=True)
def execute_template_run(self, run_id: str):
    """Execute a template run"""
    db = get_db()
    
    try:
        run_uuid = UUID(run_id)
        
        # Get template run
        template_run = db.query(TemplateRun).filter(TemplateRun.id == run_uuid).first()
        if not template_run:
            raise Exception(f"Template run {run_id} not found")
        
        # Get template
        template = db.query(Template).filter(Template.id == template_run.template_id).first()
        if not template:
            raise Exception(f"Template {template_run.template_id} not found")
        
        # Run the execution in async context
        asyncio.run(execute_template_async(db, run_uuid, template, template_run))
        
    except Exception as e:
        # Update run status to failed
        asyncio.run(update_run_status(db, run_uuid, RunStatus.FAILED, error=str(e)))
        asyncio.run(log_message(db, run_uuid, "error", f"Execution failed: {str(e)}"))
        raise
    finally:
        db.close()


async def execute_template_async(db: Session, run_id: UUID, template: Template, template_run: TemplateRun):
    """Async execution of template"""
    try:
        # Update status to running
        await update_run_status(db, run_id, RunStatus.RUNNING)
        await log_message(db, run_id, "info", "Starting template execution")
        
        # Execute template
        output_data = {}
        
        async for result in provider_service.execute_template(
            agent_config=template.agent_config,
            inputs=template_run.input,
            runtime_settings=template.runtime_settings
        ):
            result_type = result.get("type")
            
            if result_type == "log":
                level = result.get("level", "info")
                message = result.get("message", "")
                await log_message(db, run_id, level, message)
                
            elif result_type == "status":
                status = result.get("status")
                await websocket_manager.broadcast_to_room(
                    str(run_id),
                    {
                        "type": "provider_status",
                        "status": status,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                )
                
            elif result_type == "output":
                output_data = result.get("data", {})
                await log_message(db, run_id, "info", "Received output from provider")
                
            elif result_type == "error":
                error_message = result.get("message", "Unknown error")
                await update_run_status(db, run_id, RunStatus.FAILED, error=error_message)
                await log_message(db, run_id, "error", error_message)
                return
        
        # Mark as completed
        await update_run_status(db, run_id, RunStatus.COMPLETED, output=output_data)
        await log_message(db, run_id, "info", "Template execution completed successfully")
        
    except Exception as e:
        await update_run_status(db, run_id, RunStatus.FAILED, error=str(e))
        await log_message(db, run_id, "error", f"Execution error: {str(e)}")
        raise