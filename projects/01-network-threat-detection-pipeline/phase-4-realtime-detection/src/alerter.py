"""
Alert System
============
Generates alerts when threats are detected and logs them.

YOUR TASKS:
1. Implement AlertManager.__init__() to set up state and log file
2. Implement AlertManager.create_alert() to build structured alert dicts
3. Implement AlertManager.log_alert() to write JSON Lines to disk
4. Implement AlertManager.print_alert() for color-coded console output
5. Implement AlertManager.get_summary() to return detection statistics
"""

import json
import os
from datetime import datetime
from pathlib import Path

DEFAULT_LOG_DIR = Path(__file__).resolve().parent.parent / 'logs'


class AlertManager:
    """Manages threat alerts: formats, logs, and tracks statistics."""

    COLORS = {
        'LOW': '\033[92m',
        'MEDIUM': '\033[93m',
        'HIGH': '\033[91m',
        'CRITICAL': '\033[1;91m',
    }
    RESET = '\033[0m'

    def __init__(self, log_dir=None):
        self.log_dir = Path(log_dir) if log_dir else DEFAULT_LOG_DIR
        self.log_dir.mkdir(parents=True, exist_ok=True)

        self.alerts = []
        self.stats = {'LOW': 0, 'MEDIUM': 0, 'HIGH': 0, 'CRITICAL': 0}
        self.log_file = self.log_dir / 'alerts.log'
        self.total_processed = 0

    def create_alert(self, batch_num, connection_index, prediction, probability, threat_level):
        alert = {
            'timestamp': datetime.now().isoformat(timespec='seconds'),
            'alert_id': len(self.alerts) + 1,
            'batch_number': int(batch_num),
            'connection_index': int(connection_index),
            'prediction': int(prediction),          # int()/float(): numpy types can't be JSON-encoded
            'probability': round(float(probability), 4),
            'threat_level': threat_level,
        }
        self.alerts.append(alert)
        self.stats[threat_level] += 1
        return alert

    def log_alert(self, alert):
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(alert) + '\n')

    def print_alert(self, alert):
        color = self.COLORS[alert['threat_level']]
        print(f"{color}[{alert['timestamp']}] [{alert['threat_level']}] "
              f"Alert #{alert['alert_id']} — Connection #{alert['connection_index']} flagged "
              f"(probability: {alert['probability'] * 100:.1f}%){self.RESET}")

    def get_summary(self):
        total_alerts = len(self.alerts)
        rate = total_alerts / self.total_processed if self.total_processed > 0 else 0.0
        return {
            'total_alerts': total_alerts,
            'total_processed': self.total_processed,
            'alerts_by_level': dict(self.stats),
            'detection_rate': rate,
        }

if __name__ == '__main__':
    print("Testing AlertManager...")
    manager = AlertManager()
    print(f"Log file: {manager.log_file}")
    print("AlertManager initialized successfully.")
