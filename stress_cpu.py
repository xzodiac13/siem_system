# stress_cpu.py
import sys
import time
import threading
import psutil

duration = int(sys.argv[1])

def cpu_load(end_time):
    while time.time() < end_time:
        [x**2 for x in range(10000)]

threads = []
end_time = time.time() + duration
for _ in range(psutil.cpu_count()):
    t = threading.Thread(target=cpu_load, args=(end_time,))
    t.start()
    threads.append(t)

for t in threads:
    t.join()