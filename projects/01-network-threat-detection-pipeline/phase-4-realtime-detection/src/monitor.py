"""
Real-Time Monitor
=================
Main loop that ties everything together: simulate -> detect -> alert.

Run from the phase-4-realtime-detection folder:
    python src\\monitor.py
"""

import logging
import sys
import time
from pathlib import Path

# Add the phase folder (for config.py) and the src folder (for sibling modules)
_PHASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PHASE_DIR))
sys.path.insert(0, str(_PHASE_DIR / 'src'))

from simulator import load_test_data, stream_connections
from detector import load_model, classify, get_threat_level
from alerter import AlertManager
from config import MODEL_PATH, ALERT_THRESHOLD, BATCH_SIZE, TICK_INTERVAL, LOG_FILE


def run_monitor(max_batches=100):
    """Simulate traffic, detect threats, raise alerts, print a final report."""
    log_path = _PHASE_DIR / LOG_FILE
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=str(log_path), level=logging.INFO,
                        format='%(asctime)s %(message)s')

    line = '─' * 41
    print(line)
    print(' REAL-TIME NETWORK THREAT MONITOR')
    print(' Press Ctrl+C to stop')
    print(line)

    model = load_model((_PHASE_DIR / MODEL_PATH).resolve())
    X, y, _ = load_test_data()
    manager = AlertManager()

    tp = fp = fn = tn = 0
    busy_seconds = 0.0          # time spent detecting and alerting, excluding the simulated delay

    try:
        stream = stream_connections(X, y, batch_size=BATCH_SIZE, delay=TICK_INTERVAL)
        for X_batch, y_batch, batch_num in stream:
            t0 = time.perf_counter()

            _, probabilities = classify(model, X_batch)
            flagged = probabilities >= ALERT_THRESHOLD
            truth = y_batch.to_numpy()

            for i, probability in enumerate(probabilities):
                if flagged[i]:
                    level = get_threat_level(probability)
                    alert = manager.create_alert(batch_num, i, 1, probability, level)
                    manager.log_alert(alert)
                    manager.print_alert(alert)

            manager.total_processed += len(X_batch)
            tp += int((flagged & (truth == 1)).sum())
            fp += int((flagged & (truth == 0)).sum())
            fn += int((~flagged & (truth == 1)).sum())
            tn += int((~flagged & (truth == 0)).sum())
            busy_seconds += time.perf_counter() - t0

            threats = int(flagged.sum())
            summary_line = (f"[Batch {batch_num:03d}] Processed {len(X_batch)} connections "
                            f"| Threats: {threats} | Normal: {len(X_batch) - threats}")
            print(summary_line)
            logging.info(summary_line)

            if batch_num >= max_batches:
                break
    except KeyboardInterrupt:
        print("\nStopped by user.")

    summary = manager.get_summary()
    total = summary['total_processed']
    if total == 0:
        print("No connections processed.")
        return

    levels = ', '.join(f"{name}: {count}" for name, count in summary['alerts_by_level'].items())
    attacks = tp + fn

    print(line)
    print(' FINAL REPORT')
    print(f" Total connections analyzed: {total}")
    print(f" Threats detected: {summary['total_alerts']} ({summary['detection_rate']:.1%})")
    print(f" Alerts by level: {levels}")
    if attacks:
        print(f" True detection rate (attack recall): {tp / attacks:.1%}")
    else:
        print(" No real attacks in this sample")
    print(f" Overall accuracy: {(tp + tn) / total:.1%} | False alarms: {fp} | Missed attacks: {fn}")
    print(f" Alert threshold: {ALERT_THRESHOLD}")
    print(f" Processing speed: {total / busy_seconds:,.0f} connections/second (excluding simulated delay)")
    print(line)


if __name__ == '__main__':
    run_monitor()