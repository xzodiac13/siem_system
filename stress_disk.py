# stress_disk.py
import sys
import tempfile
import time
import os

duration = int(sys.argv[1])
file_path = os.path.join(tempfile.gettempdir(), "disk_stress_test.tmp")
chunk_size = 1024 * 1024  # 1MB

end_time = time.time() + duration

with open(file_path, "wb") as f:
    while time.time() < end_time:
        f.write(os.urandom(chunk_size))  # записываем случайные данные
        f.flush()

os.remove(file_path)  # удаляем файл после теста