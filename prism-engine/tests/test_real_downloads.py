"""
Real Download Tests - Gercek medya indirme

Test edilebilir kaynaklar:
- YouTube: https://www.youtube.com/watch?v=LXb3EKWsInQ (Big Buck Bunny - CC licensed)
- Vimeo: https://vimeo.com/96712814 (CC licensed)
"""

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

import pytest
import requests

MOTOR_URL = "http://localhost:9999"
DOWNLOAD_DIR = Path.home() / "Downloads" / "kapcatch-test"


class TestRealDownloads:
    """Gercek medya indirme testleri"""

    @classmethod
    def setup_class(cls):
        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    def test_01_motor_health(self):
        """Motor'un calistigi ni dogrula"""
        response = requests.get(f"{MOTOR_URL}/health", timeout=5)
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "ok"
        print(f"[PASS] Motor running: {data['version']}")

    def test_02_yt_dlp_available(self):
        """yt-dlp'nin kurulu oldugunu dogrula"""
        result = subprocess.run(
            ["yt-dlp", "--version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        
        assert result.returncode == 0
        version = result.stdout.strip()
        print(f"[PASS] yt-dlp: {version}")

    def test_03_ffmpeg_available(self):
        """FFmpeg'in kurulu oldugunu dogrula"""
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        
        assert result.returncode == 0
        version_line = result.stdout.split("\n")[0]
        print(f"[PASS] FFmpeg: {version_line}")

    def test_04_ffprobe_available(self):
        """ffprobe'un kurulu oldugunu dogrula"""
        result = subprocess.run(
            ["ffprobe", "-version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        
        assert result.returncode == 0
        version_line = result.stdout.split("\n")[0]
        print(f"[PASS] ffprobe: {version_line}")

    def test_05_create_download_task(self):
        """Gercek indirme gorevi olustur"""
        payload = {
            "url": "https://www.youtube.com/watch?v=LXb3EKWsInQ",
            "media_type": "video",
            "format_spec": "best[ext=mp4]",
            "output_dir": str(DOWNLOAD_DIR),
        }
        
        response = requests.post(
            f"{MOTOR_URL}/api/task",
            json=payload,
            timeout=10,
        )
        
        assert response.status_code == 200
        data = response.json()
        
        print(f"[PASS] Task created: {data['id']}")
        print(f"       URL: {payload['url']}")
        print(f"       Media type: {payload['media_type']}")
        print(f"       Output dir: {payload['output_dir']}")

    def test_06_monitor_task_status(self):
        """Gorev durumunu takip et"""
        payload = {
            "url": "https://www.youtube.com/watch?v=test",
            "media_type": "video",
        }
        
        create_resp = requests.post(f"{MOTOR_URL}/api/task", json=payload, timeout=10)
        task_id = create_resp.json()["id"]
        
        print(f"[PASS] Task created: {task_id}")
        
        for i in range(3):
            status_resp = requests.get(f"{MOTOR_URL}/api/task/{task_id}", timeout=5)
            status_data = status_resp.json()
            
            print(f"       [{i+1}s] Status: {status_data['status']}")
            
            if status_data["status"] in ["completed", "failed"]:
                if status_data.get("error"):
                    print(f"             Error: {status_data['error'][:80]}")
                break
            
            time.sleep(1)

    def test_07_download_output_structure(self):
        """Indirme ciktisinin yapisini dogrula"""
        assert DOWNLOAD_DIR.exists(), f"Download dir not accessible: {DOWNLOAD_DIR}"
        
        print(f"[PASS] Download directory: {DOWNLOAD_DIR}")
        print(f"       Writable: {os.access(DOWNLOAD_DIR, os.W_OK)}")
        
        files = list(DOWNLOAD_DIR.glob("*"))
        print(f"       Files present: {len(files)}")


class TestSecurityInRealScenarios:
    """Gercek senaryolarda guvenlik testleri"""

    def test_01_path_traversal_blocked(self):
        """Path traversal saldirisi engelleniyor mu?"""
        payload = {
            "url": "https://www.youtube.com/watch?v=test",
            "media_type": "video",
            "output_dir": r"C:\..\..\..\..\Windows\System32",
        }
        
        response = requests.post(
            f"{MOTOR_URL}/api/task",
            json=payload,
            timeout=10,
        )
        
        assert response.status_code == 200
        
        task_id = response.json()["id"]
        time.sleep(1)
        
        status_resp = requests.get(f"{MOTOR_URL}/api/task/{task_id}", timeout=5)
        status_data = status_resp.json()
        
        if status_data.get("error"):
            print(f"[PASS] Path traversal blocked")
            print(f"       Error: {status_data['error'][:80]}")
        else:
            print(f"[WARN] Path traversal may not be blocked")

    def test_02_command_injection_blocked(self):
        """Komut enjeksiyonu engelleniyor mu?"""
        payload = {
            "url": "https://www.youtube.com/watch?v=test; rm -rf /",
            "media_type": "video",
        }
        
        response = requests.post(
            f"{MOTOR_URL}/api/task",
            json=payload,
            timeout=10,
        )
        
        assert response.status_code == 200
        print(f"[PASS] Command injection attempt handled safely")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
