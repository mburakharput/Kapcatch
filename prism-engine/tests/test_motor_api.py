"""
Kapcatch Motor API Integration Tests

Real running motor'a karşı test et.
Motor: python main.py --port 9999
"""

import json
import time
import requests
import pytest

# Motor endpoint
MOTOR_URL = "http://localhost:9999"


class TestMotorAPI:
    """Motor API tests — running instance'a karşı"""

    def test_01_health_endpoint(self):
        """Test /health endpoint"""
        response = requests.get(f"{MOTOR_URL}/health", timeout=5)
        assert response.status_code == 200, f"Health check failed: {response.status_code}"
        
        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data
        assert data["workers"] == 2
        assert data["tasks_count"] >= 0

    def test_02_create_task(self):
        """Test POST /api/task"""
        payload = {
            "url": "https://www.youtube.com/watch?v=test",
            "media_type": "video",
            "format_spec": "best[ext=mp4]",
        }
        
        response = requests.post(
            f"{MOTOR_URL}/api/task",
            json=payload,
            timeout=5,
        )
        assert response.status_code == 200
        
        data = response.json()
        assert "id" in data
        assert data["status"] == "pending"
        assert data["media_type"] == "video"
        
        # Store for later tests
        return data["id"]

    def test_03_get_task_status(self):
        """Test GET /api/task/{id}"""
        # Create task first
        payload = {
            "url": "https://www.youtube.com/watch?v=test",
            "media_type": "video",
        }
        create_resp = requests.post(f"{MOTOR_URL}/api/task", json=payload, timeout=5)
        task_id = create_resp.json()["id"]
        
        # Query status
        response = requests.get(f"{MOTOR_URL}/api/task/{task_id}", timeout=5)
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == task_id
        assert data["status"] in ["pending", "downloading", "processing", "completed", "failed"]

    def test_04_get_nonexistent_task(self):
        """Test GET /api/task/{id} with invalid ID"""
        response = requests.get(f"{MOTOR_URL}/api/task/invalid_id", timeout=5)
        assert response.status_code == 404

    def test_05_list_tasks(self):
        """Test GET /api/tasks"""
        response = requests.get(f"{MOTOR_URL}/api/tasks", timeout=5)
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 0

    def test_06_list_tasks_with_filter(self):
        """Test GET /api/tasks?status=pending"""
        response = requests.get(f"{MOTOR_URL}/api/tasks?status=pending", timeout=5)
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        # All must be pending
        for task in data:
            assert task["status"] == "pending"

    def test_07_cancel_task(self):
        """Test POST /api/task/{id}/cancel"""
        # Create task
        payload = {
            "url": "https://www.youtube.com/watch?v=test",
            "media_type": "video",
        }
        create_resp = requests.post(f"{MOTOR_URL}/api/task", json=payload, timeout=5)
        task_id = create_resp.json()["id"]
        
        # Cancel task
        response = requests.post(f"{MOTOR_URL}/api/task/{task_id}/cancel", timeout=5)
        assert response.status_code == 200
        
        data = response.json()
        assert data["ok"] is True
        
        # Verify cancelled
        status_resp = requests.get(f"{MOTOR_URL}/api/task/{task_id}", timeout=5)
        status_data = status_resp.json()
        assert status_data["status"] == "cancelled"

    def test_08_security_malicious_output_dir(self):
        """Test path traversal prevention"""
        payload = {
            "url": "https://www.youtube.com/watch?v=test",
            "media_type": "video",
            "output_dir": "C:\\Windows\\System32",
        }
        
        create_resp = requests.post(f"{MOTOR_URL}/api/task", json=payload, timeout=5)
        task_id = create_resp.json()["id"]
        
        # Wait for worker to process
        time.sleep(1)
        
        # Check status
        status_resp = requests.get(f"{MOTOR_URL}/api/task/{task_id}", timeout=5)
        status_data = status_resp.json()
        
        # Must be blocked or failed with security error
        assert status_data["error"] is not None, "Malicious path should be rejected"
        # Check for Turkish or English security message
        error_msg = status_data["error"].lower()
        assert "guvenlik" in error_msg or "security" in error_msg or "yazma izni" in error_msg

    def test_09_invalid_request(self):
        """Test invalid request payload"""
        payload = {
            "media_type": "video",
            # Missing 'url'
        }
        
        response = requests.post(
            f"{MOTOR_URL}/api/task",
            json=payload,
            timeout=5,
        )
        # Should be 422 Validation Error
        assert response.status_code == 422


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
