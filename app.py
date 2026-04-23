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