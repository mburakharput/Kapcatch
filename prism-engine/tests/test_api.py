"""
Kapcatch Motor API Tests

Test suite:
- Health endpoint
- Task creation
- Task status queries
- Task cancellation
- Error scenarios
"""

import asyncio
import json
import pytest
from httpx import AsyncClient

from core.task_manager import TaskManager
from api.server import create_app


@pytest.fixture
async def client():
    """FastAPI test client"""
    task_manager = TaskManager(workers=2)
    app = create_app(task_manager)
    
    # Start worker pool
    await task_manager.start()
    
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac, task_manager
    
    task_manager.shutdown()


@pytest.mark.asyncio
async def test_health_endpoint(client):
    """Test /health endpoint"""
    client_obj, _ = client
    response = await client_obj.get("/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data
    assert data["workers"] == 2


@pytest.mark.asyncio
async def test_api_health_endpoint(client):
    """Test /api/health endpoint"""
    client_obj, _ = client
    response = await client_obj.get("/api/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


@pytest.mark.asyncio
async def test_create_task(client):
    """Test POST /api/task"""
    client_obj, task_manager = client
    
    payload = {
        "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "media_type": "video",
        "format_spec": "best[ext=mp4]",
    }
    
    response = await client_obj.post("/api/task", json=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert "id" in data
    assert data["status"] == "pending"
    assert data["media_type"] == "video"
    assert data["url"] == payload["url"]


@pytest.mark.asyncio
async def test_get_task_status(client):
    """Test GET /api/task/{id}"""
    client_obj, task_manager = client
    
    # Create task
    payload = {
        "url": "https://www.youtube.com/watch?v=test",
        "media_type": "video",
    }
    create_resp = await client_obj.post("/api/task", json=payload)
    task_id = create_resp.json()["id"]
    
    # Query status
    status_resp = await client_obj.get(f"/api/task/{task_id}")
    assert status_resp.status_code == 200
    
    data = status_resp.json()
    assert data["id"] == task_id
    assert data["status"] in ["pending", "downloading"]


@pytest.mark.asyncio
async def test_get_nonexistent_task(client):
    """Test GET /api/task/{id} with invalid ID"""
    client_obj, _ = client
    
    response = await client_obj.get("/api/task/invalid_id")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_cancel_task(client):
    """Test POST /api/task/{id}/cancel"""
    client_obj, task_manager = client
    
    # Create task
    payload = {
        "url": "https://www.youtube.com/watch?v=test",
        "media_type": "video",
    }
    create_resp = await client_obj.post("/api/task", json=payload)
    task_id = create_resp.json()["id"]
    
    # Cancel task
    cancel_resp = await client_obj.post(f"/api/task/{task_id}/cancel")
    assert cancel_resp.status_code == 200
    
    data = cancel_resp.json()
    assert data["ok"] is True
    
    # Verify cancelled
    status_resp = await client_obj.get(f"/api/task/{task_id}")
    status_data = status_resp.json()
    assert status_data["status"] == "cancelled"


@pytest.mark.asyncio
async def test_list_tasks(client):
    """Test GET /api/tasks"""
    client_obj, task_manager = client
    
    # Create multiple tasks
    for i in range(3):
        payload = {
            "url": f"https://www.youtube.com/watch?v=test{i}",
            "media_type": "video",
        }
        await client_obj.post("/api/task", json=payload)
    
    # List all
    response = await client_obj.get("/api/tasks")
    assert response.status_code == 200
    
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 3


@pytest.mark.asyncio
async def test_list_tasks_with_filter(client):
    """Test GET /api/tasks?status=pending"""
    client_obj, task_manager = client
    
    # Create task
    payload = {
        "url": "https://www.youtube.com/watch?v=test",
        "media_type": "video",
    }
    await client_obj.post("/api/task", json=payload)
    
    # Filter by pending status
    response = await client_obj.get("/api/tasks?status=pending")
    assert response.status_code == 200
    
    data = response.json()
    assert isinstance(data, list)
    # At least our task
    assert len(data) >= 1
    # All must be pending
    for task in data:
        assert task["status"] == "pending"


@pytest.mark.asyncio
async def test_invalid_request(client):
    """Test invalid request payload"""
    client_obj, _ = client
    
    # Missing required field
    payload = {
        "media_type": "video",
    }
    
    response = await client_obj.post("/api/task", json=payload)
    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_cleanup_endpoint(client):
    """Test POST /api/cleanup"""
    client_obj, _ = client
    
    response = await client_obj.post("/api/cleanup?max_age_hours=24")
    assert response.status_code == 200
    
    data = response.json()
    assert data["ok"] is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
