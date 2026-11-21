"""Offline engine boot regression: verify startup sequence without opening a port."""
from __future__ import annotations

import logging
import sys
import unittest
from unittest.mock import Mock, patch

import main as motor_main

class EngineStartupTests(unittest.TestCase):
    def test_motor_constructs_task_manager_before_configuring_workers(self):
        app=Mock()
        app.on_event.side_effect=lambda name: lambda function: function
        manager=Mock()
        manager.workers_count=6
        manager.start=Mock()
        manager.shutdown=Mock()
        with patch.object(sys,'argv',['main.py','--host','127.0.0.1','--port','10099',
                                      '--workers','6']), \
             patch('core.task_manager.TaskManager',return_value=manager) as factory, \
             patch('api.server.create_app',return_value=app), \
             patch('security.get_token',return_value='test-token'), \
             patch('logging.handlers.RotatingFileHandler',return_value=logging.NullHandler()), \
             patch('logging.root.addHandler'), \
             patch('uvicorn.run') as launch:
            motor_main.main()
        factory.assert_called_once_with(workers=6)
        launch.assert_called_once()
        self.assertEqual(launch.call_args.kwargs['host'],'127.0.0.1')
        self.assertEqual(launch.call_args.kwargs['port'],10099)

    def test_motor_rejects_nonloopback_address(self):
        with patch.object(sys,'argv',['main.py','--host','0.0.0.0']), \
             patch('security.get_token') as token:
            with self.assertRaises(SystemExit):
                motor_main.main()
            token.assert_not_called()

if __name__ == '__main__':
    unittest.main()
