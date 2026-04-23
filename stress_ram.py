# stress_ram.py
import sys
import time
import psutil

duration = int(sys.argv[1])  # продолжительность теста в секундах
allocated = []

# размер одного блока в байтах (здесь 1GB = 1024*1024*1024)
block_size = 1024 * 1024 * 1024
num_blocks = 1  # 1GB

try:
    start_time = time.time()

    # выделяем память
    for _ in range(num_blocks):
        allocated.append(bytearray(block_size))
        time.sleep(0.05)  # небольшая пауза, чтобы ОС не заблокировалась

    # держим нагрузку ровно duration секунд
    while time.time() - start_time < duration:
        time.sleep(0.1)

finally:
    allocated.clear()