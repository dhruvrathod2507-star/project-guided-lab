"""
Report Generator
================
Builds plain-text security reports from the statistics the dashboard collects.
Every number in a report comes from the data passed in, nothing is hardcoded.
"""

from datetime import datetime

_TITLES = {
    'daily_summary': 'Daily Summary',
    'threat_analysis': 'Threat Analysis Report',
    'model_performance': 'Model Performance Report',
}
LEVELS = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']
WIDTH = 64


def _normalize(report_type):
    """Accept 'Daily Summary', 'daily_summary', 'Threat Analysis Report', etc."""
    key = str(report_type).strip().lower().replace(' ', '_')
    if key.endswith('_report'):
        key = key[:-len('_report')]
    if key not in _TITLES:
        raise ValueError(f"Unknown report type: {report_type!r}")
    return key


def _header(title):
    return ['=' * WIDTH,
            f" NETWORK THREAT DETECTION - {title.upper()}",
            f" Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            '=' * WIDTH, '']


def _daily_summary(data):
    monitor = data.get('monitor', {})
    connections = monitor.get('connections', 0)
    alerts = monitor.get('alerts', 0)
    levels = monitor.get('by_level', {})
    critical = levels.get('CRITICAL', 0)

    lines = ["EXECUTIVE SUMMARY"]
    if connections:
        lines.append(f"The detector analyzed {connections:,} connections in its most recent run and "
                     f"raised {alerts:,} alerts ({alerts / connections:.1%} of traffic). "
                     f"{critical:,} alerts were rated CRITICAL.")
    else:
        lines.append("No monitoring run was found. Run the Phase 4 monitor to generate alerts.")
    lines.append("Note: the traffic is a replay of the KDDTest+ benchmark, not a live network capture.")

    lines += ["", "KEY STATISTICS",
              f"  Connections analyzed : {connections:,}",
              f"  Alerts raised        : {alerts:,}"]
    for level in LEVELS:
        lines.append(f"  {level:<8} alerts     : {levels.get(level, 0):,}")

    lines += ["", "DETAILED FINDINGS"]
    if alerts:
        lines.append(f"  CRITICAL alerts make up {critical / alerts:.1%} of all alerts.")
        lines.append("  Threat levels come from the model's attack probability:")
        lines.append("  LOW below 0.30, MEDIUM below 0.60, HIGH below 0.85, CRITICAL from 0.85.")
    else:
        lines.append("  No alerts to analyze.")

    lines += ["", "RECOMMENDATIONS",
              "  1. Review CRITICAL alerts first; the model is most confident about these.",
              "  2. Read the Model Performance Report before changing the alert threshold:",
              "     a lower threshold catches more attacks but raises more false alarms."]
    return lines


def _threat_analysis(data):
    dataset = data.get('dataset', {})
    model = data.get('model', {})
    recall = model.get('recall_by_category', {})
    counts = dataset.get('category_counts', {})
    total = dataset.get('records', 0)
    threshold = model.get('threshold', 0.0)

    lines = ["EXECUTIVE SUMMARY"]
    weakest = None
    if recall:
        weakest, weak_row = min(recall.items(), key=lambda item: item[1]['recall_%'])
        strongest, strong_row = max(recall.items(), key=lambda item: item[1]['recall_%'])
        lines.append(f"On the KDDTest+ benchmark, {strongest} attacks are detected most reliably "
                     f"({strong_row['recall_%']:.1f}%) and {weakest} attacks least reliably "
                     f"({weak_row['recall_%']:.1f}%).")
    else:
        lines.append("No detection results are available.")

    lines += ["", "TRAINING DATA BY CATEGORY"]
    for name, count in counts.items():
        share = count / total if total else 0.0
        lines.append(f"  {name:<8} {count:>8,}  ({share:.2%})")

    lines += ["", f"DETECTION BY ATTACK CATEGORY (KDDTest+, threshold {threshold:.2f})"]
    for name, row in recall.items():
        lines.append(f"  {name:<8} {int(row['detected']):>6,} of {int(row['total']):>6,} detected  "
                     f"({row['recall_%']:.1f}%)")

    lines += ["", "DETAILED FINDINGS"]
    if weakest:
        lines.append(f"  {weakest} has {counts.get(weakest, 0):,} training records "
                     f"({counts.get(weakest, 0) / total:.2%} of the data)." if total else
                     f"  {weakest} is the weakest category.")
    lines.append("  KDDTest+ also contains attack types that never appear in the training data.")

    lines += ["", "RECOMMENDATIONS"]
    if weakest and recall[weakest]['recall_%'] < 50:
        lines.append(f"  1. Collect more labeled {weakest} examples; the model has seen too few.")
    else:
        lines.append("  1. Keep monitoring the weakest category as new data arrives.")
    lines += ["  2. Add an anomaly detector trained on normal traffic to flag attacks the",
              "     classifier has never seen.",
              "  3. Re-evaluate on KDDTest+ after any change, not only on a random split."]
    return lines


def _model_performance(data):
    model = data.get('model', {})
    result = model.get('result', {})
    phase3 = data.get('phase3_results', {})

    lines = ["EXECUTIVE SUMMARY"]
    if result:
        lines.append(f"The {model.get('name', 'model')} scores {result['accuracy']:.1%} accuracy and catches "
                     f"{result['attack_recall']:.1%} of attacks on KDDTest+ at alert threshold "
                     f"{result['threshold']:.2f}.")
        random_split = phase3.get('Random Forest', {}).get('accuracy')
        if random_split:
            lines.append(f"On a random split of the training file the same model scored {random_split:.1%}. "
                         f"The gap shows how much harder previously unseen attack types are.")
    else:
        lines.append("No model results are available.")

    if result:
        lines += ["", f"KDDTEST+ RESULTS (threshold {result['threshold']:.2f})",
                  f"  Accuracy             : {result['accuracy']:.1%}",
                  f"  Attack recall        : {result['attack_recall']:.1%}",
                  f"  Precision            : {result['precision']:.1%}",
                  f"  False alarms         : {result['fp']:,} ({result['false_alarm_rate']:.1%} of normal traffic)",
                  f"  Missed attacks       : {result['fn']:,}",
                  "",
                  "CONFUSION MATRIX",
                  f"  True normal  : {result['tn']:,}    False alarms     : {result['fp']:,}",
                  f"  Missed attack: {result['fn']:,}    Detected attacks : {result['tp']:,}"]

    if phase3:
        lines += ["", "PHASE 3 COMPARISON (random split, the easy test)"]
        for name, metrics in phase3.items():
            lines.append(f"  {name:<20} accuracy {metrics['accuracy']:.4f}   "
                         f"attack recall {metrics['attack_recall']:.4f}")

    lines += ["", "RECOMMENDATIONS",
              "  1. Choose the alert threshold by the cost of a missed attack versus a false alarm.",
              "  2. Judge the model on KDDTest+, not on the random split.",
              "  3. Track attack recall per category, not only overall accuracy."]
    return lines


def generate_report(report_type, data=None):
    """Return a formatted report as a string."""
    data = data or {}
    key = _normalize(report_type)
    builders = {
        'daily_summary': _daily_summary,
        'threat_analysis': _threat_analysis,
        'model_performance': _model_performance,
    }
    lines = _header(_TITLES[key]) + builders[key](data)
    lines += ["", '-' * WIDTH, "Generated by the Network Threat Detection Dashboard"]
    return "\n".join(lines)