# anomaly_detector.py
from sklearn.ensemble import IsolationForest
import pandas as pd

def detect_anomalies_with_feature(df):
    features = ["cpu", "ram", "disk", "network"]
    feature_scores = {}
    predictions = []
    features_anomaly = []

    # Вычисляем score для каждого признака отдельно
    for f in features:
        model = IsolationForest(contamination=0.05, random_state=42)
        model.fit(df[[f]])
        feature_scores[f] = model.decision_function(df[[f]])
    
    for i in range(len(df)):
        # Определяем наиболее аномальный признак
        scores = {f: feature_scores[f][i] for f in features}
        min_feature = min(scores, key=scores.get)
        features_anomaly.append(min_feature)
        # Если хоть один score < 0, это аномалия
        if any(score < 0 for score in scores.values()):
            predictions.append(-1)
        else:
            predictions.append(1)

    df["anomaly"] = predictions
    df["score"] = [min([feature_scores[f][i] for f in features]) for i in range(len(df))]
    df["feature"] = features_anomaly

    return df

# app.py
import streamlit as st
import pandas as pd
import altair as alt
import socket
import psutil
from datetime import datetime, timedelta
from streamlit_autorefresh import st_autorefresh
import threading
import time
import os
import subprocess

# --- Время старта мониторинга ---
if "monitor_start" not in st.session_state:
    st.session_state.monitor_start = datetime.now()

# --- Автообновление каждые 3 секунды ---
st_autorefresh(interval=3000, key="datarefresh")

# --- Заголовок ---
st.title("Система мониторинга ИТ-инфраструктуры (в реальном времени)")

# --- Информация о хосте ---
st.subheader("Информация о хосте и системе мониторинга")
host_name = socket.gethostname()
uptime_host = datetime.now() - datetime.fromtimestamp(psutil.boot_time())
uptime_monitor = datetime.now() - st.session_state.monitor_start
st.markdown(f"""
- **Хост:** {host_name}  
- **Время работы хоста:** {str(uptime_host).split('.')[0]}  
- **Время работы системы мониторинга:** {str(uptime_monitor).split('.')[0]}  
- **Системное время:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
""")

# --- Сетевые характеристики хоста ---
st.subheader("Сетевые характеристики хоста")
net_info = []
for iface_name, iface_addrs in psutil.net_if_addrs().items():
    ip, mask, mac = "-", "-", "-"
    for addr in iface_addrs:
        if addr.family.name == 'AF_INET':
            ip = addr.address
            mask = addr.netmask
        if addr.family.name == 'AF_LINK':
            mac = addr.address
    net_info.append((iface_name, ip, mask, mac))
net_df = pd.DataFrame(net_info, columns=["Интерфейс", "IP", "Маска", "MAC"])
st.dataframe(net_df)

# --- Пояснение колонок CSV ---
st.markdown("""
**Описание колонок CSV метрик:**  
- `timestamp` — время снятия метрики  
- `cpu` — загрузка CPU (%)  
- `ram` — использование RAM (%)  
- `disk` — использование диска (%)  
- `network` — общий трафик (bytes sent + received)  
- `anomaly` — метка аномалии (1 = нормальное состояние, -1 = аномалия)  
- `score` — оценка аномалии  
- `feature` — по какому признаку была обнаружена аномалия
""")

# --- Загрузка данных ---
try:
    df = pd.read_csv("data/metrics.csv", parse_dates=["timestamp"])
except FileNotFoundError:
    st.warning("CSV метрик ещё не создан. Подождите, пока main.py соберёт данные.")
    st.stop()

if 'anomaly' not in df.columns:
    df['anomaly'] = 1
    df['score'] = 0.0
if 'feature' not in df.columns:
    df['feature'] = "—"

# --- Фильтр по времени ---
time_window = st.selectbox("Показать данные за:", ["Последние 1 мин", "Последние 5 мин", "Последние 10 мин", "Все время"])
if time_window != "Все время":
    minutes = {"Последние 1 мин":1, "Последние 5 мин":5, "Последние 10 мин":10}[time_window]
    cutoff = datetime.now() - timedelta(minutes=minutes)
    df_plot = df[df["timestamp"] >= cutoff].copy()
else:
    df_plot = df.copy()

# --- Вычисление сетевого трафика ---
df_plot['network_delta'] = df_plot['network'].diff().fillna(0)
latest = df.iloc[-1]
total_network = df["network"].sum() / 1e6
current_network = df_plot['network_delta'].iloc[-1] / 1e6

# --- Панель текущих показателей ---
st.subheader("Текущие показатели")
col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("CPU (%)", f"{latest['cpu']:.1f}")
col2.metric("RAM (%)", f"{latest['ram']:.1f}")
col3.metric("Disk (%)", f"{latest['disk']:.1f}")
col4.metric("Network (MB/s)", f"{current_network:.1f}")
col5.metric("Total Network (MB)", f"{total_network:.1f}")

# --- Health Status ---
def assess_health(latest_row):
    anomaly = latest_row['anomaly'] == -1
    cpu_high = latest_row['cpu'] > 85
    ram_high = latest_row['ram'] > 90
    disk_high = latest_row['disk'] > 90
    if anomaly or cpu_high or ram_high or disk_high:
        if cpu_high or ram_high or disk_high:
            return "Критично", "red"
        else:
            return "Предупреждение", "orange"
    return "Здорово", "green"

health_status, health_color = assess_health(latest)
st.subheader("Состояние информационной системы")
st.markdown(f"<h3 style='color:{health_color}'>{health_status}</h3>", unsafe_allow_html=True)

# --- Выбор метрики ---
metric = st.selectbox("Выберите метрику для графика", ["cpu", "ram", "disk", "network_delta"])

# --- График ---
st.subheader(f"График {metric.upper()} с подсветкой аномалий")
chart = alt.Chart(df_plot).mark_line(point=True).encode(
    x=alt.X("timestamp:T", title="Время", axis=alt.Axis(format="%H:%M:%S", labelAngle=0)),
    y=alt.Y(f"{metric}:Q", title=metric.upper()),
    color=alt.condition(
        alt.datum.anomaly == -1,
        alt.value("red"),
        alt.value("blue")
    ),
    tooltip=["timestamp:T", f"{metric}:Q", "anomaly", "score", "feature"]
).interactive()
st.altair_chart(chart, use_container_width=True)

# --- Логи и аномалии ---
st.subheader("Все логи")
st.dataframe(df)
st.subheader("Последние аномалии")
anomalies = df[df["anomaly"] == -1].sort_values("timestamp", ascending=False)
st.dataframe(anomalies)

# --- Статистика ---
st.subheader("Статистика по выбранной метрике")
stats = df[[metric, "anomaly", "score"]].describe()
st.write(stats)

# --- Стресс-тесты ---
st.subheader("Стресс-тесты хоста")
stress_duration = st.slider("Длительность стресс-теста (секунд)", min_value=5, max_value=60, value=10)
ram_size_gb = st.selectbox("Выберите нагрузку RAM (ГБ)", [1, 2, 4, 8, 15])

def run_in_thread(func, *args):
    thread = threading.Thread(target=func, args=args)
    thread.start()

# --- CPU тест ---
def cpu_test(duration_sec):
    def load():
        end_time = time.time() + duration_sec
        while time.time() < end_time:
            [x**2 for x in range(10000)]
    threads = []
    for _ in range(psutil.cpu_count()):
        t = threading.Thread(target=load)
        t.start()
        threads.append(t)
    for t in threads:
        t.join()

# --- RAM тест ---
def ram_test(duration_sec, gb=1):
    block_size = 1024*1024*1024  # 1GB
    blocks = [bytearray(block_size) for _ in range(gb)]
    try:
        time.sleep(duration_sec)
    finally:
        del blocks

# --- Disk тест ---
def disk_test(duration_sec, path="/tmp", size_mb=100):
    tmp_file = os.path.join(path, "stress_test.tmp")
    end_time = time.time() + duration_sec
    with open(tmp_file, "wb") as f:
        while time.time() < end_time:
            f.write(os.urandom(size_mb*1024*1024))
            f.flush()
    os.remove(tmp_file)

st.markdown("⚠️ Стресс-тесты нагружают систему! Используйте осторожно.")
col_cpu, col_ram, col_disk = st.columns(3)

if col_cpu.button("CPU Test"):
    run_in_thread(cpu_test, stress_duration)
    st.success("CPU стресс-тест запущен!")

if col_ram.button("RAM Test"):
    run_in_thread(ram_test, stress_duration, ram_size_gb)
    st.success(f"RAM стресс-тест {ram_size_gb} ГБ запущен!")

if col_disk.button("Disk Test"):
    run_in_thread(disk_test, stress_duration)
    st.success("Disk стресс-тест запущен!")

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

# main.py
import pandas as pd
import time
from collector import collect_metrics
from preprocessing import preprocess_data
from anomaly_detector import detect_anomalies_with_feature

data = []

while True:
    metrics = collect_metrics()
    data.append(metrics)

    df = pd.DataFrame(data)
    df.to_csv("data/metrics.csv", index=False)

    # Нормализация данных для модели
    _, scaled = preprocess_data("data/metrics.csv")
    
    # Обнаружение аномалий с указанием признака
    df = detect_anomalies_with_feature(df)

    df.to_csv("data/metrics.csv", index=False)
    time.sleep(2)

# preprocessing.py
import pandas as pd
from sklearn.preprocessing import StandardScaler

def preprocess_data(path):
    df = pd.read_csv(path)
    df = df.dropna()

    features = df[["cpu", "ram", "disk", "network"]]

    scaler = StandardScaler()
    scaled = scaler.fit_transform(features)

    return df, scaled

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

a = []
while True:
    a.append("A" * 10_000_000)