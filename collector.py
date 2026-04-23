# collector.py
import psutil
from datetime import datetime

# сохраняем предыдущие значения сети
prev = {"bytes": None, "time": None}

def collect_metrics():
    global prev
    now = datetime.now()
    net = psutil.net_io_counters()
    total_bytes = net.bytes_sent + net.bytes_recv

    # если это первый замер
    if prev["bytes"] is None:
        speed = 0
    else:
        delta_bytes = total_bytes - prev["bytes"]
        delta_time = (now - prev["time"]).total_seconds()
        speed = delta_bytes / delta_time  # байт/сек

    prev["bytes"] = total_bytes
    prev["time"] = now

    return {
        "timestamp": now,
        "cpu": psutil.cpu_percent(interval=1),
        "ram": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage('/').percent,
        "network": speed  # скорость трафика, а не суммарно
    }