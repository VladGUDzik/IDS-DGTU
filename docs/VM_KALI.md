# Подключение VM (Kali) к IDS

Инструкция для лабораторного стенда: **Windows-хост** с IDS слушает TCP-порт, **Kali Linux (VM)** отправляет flow-события в формате JSON Lines (по одному JSON на строку).

---

## 1. Схема сети

```
┌─────────────────────┐         TCP :9999          ┌─────────────────────┐
│  Windows (IDS)      │ ◄───────────────────────── │  Kali Linux (VM)    │
│  python -m src      │    JSON Lines (flow_v1)    │  sender / Zeek      │
│  источник: kali_vm  │                            │  атаки / скан        │
└─────────────────────┘                            └─────────────────────┘
         ▲                                                    │
         │                                                    │
    Metasploitable / жертва ◄────────────────────────────────┘
    (опционально, та же сеть VirtualBox/VMware)
```

- IDS **не** сканирует сеть сам — он **принимает** события от агента на Kali.
- Порт по умолчанию: **9999** (`config.yaml` → `realtime.kali_socket_port`).

---

## 2. Подготовка Windows (хост IDS)

### 2.1. Установка проекта

```powershell
cd D:\DGTU\NIR
pip install -r requirements.txt
```

### 2.2. Разрешить входящие на порт 9999 (PowerShell от администратора)

```powershell
New-NetFirewallRule -DisplayName "IDS Kali Socket" -Direction Inbound -Protocol TCP -LocalPort 9999 -Action Allow
```

### 2.3. Узнать IP Windows в сети VM

```powershell
ipconfig
```

Пример: `192.168.56.1` (часто Host-Only / Internal Network в VirtualBox).

### 2.4. Запуск IDS с приёмом с Kali

**Вариант A — десктоп:**

1. `python -m src`
2. **Мониторинг** → источник **«Сокет Kali → IDS»**
3. **Старт** (монитор ждёт первое TCP-подключение с VM)

**Вариант B — CLI:**

```powershell
python -m src.realtime_runner --mode kali_vm --batch-size 8 --delay-ms 400 --duration-sec 600
```

Пока монитор запущен, на Kali выполняйте отправку (шаг 4).

---

## 3. Подготовка Kali (гостевая VM)

### 3.1. Сеть

- Режим адаптера: **Host-Only** или **Internal Network** (чтобы VM видела IP Windows).
- Проверка с Kali:

```bash
ping -c 3 192.168.56.1
```

Подставьте IP вашего Windows-хоста.

### 3.2. Python на Kali

```bash
sudo apt update
sudo apt install -y python3 python3-pip git
```

### 3.3. Скопировать утилиты на Kali

С Windows (путь к проекту) скопируйте папку `tools/` на Kali, например:

```bash
# на Kali, если есть общая папка / scp:
mkdir -p ~/ids-tools
# scp с Windows:
# scp tools/local_attack_sender.py tools/zeek_to_ids_sender.py user@kali-ip:~/ids-tools/
```

Минимум нужны:

- `local_attack_sender.py` — быстрые синтетические сценарии
- `zeek_to_ids_sender.py` — если используете Zeek

---

## 4. Отправка событий с VM

### 4.1. Синтетические сценарии (без Zeek)

На **Kali**, после того как IDS на Windows в режиме **Старт** / `kali_vm`:

```bash
cd ~/ids-tools

# Нормальный трафик (~15 с, 8 событий/с)
python3 local_attack_sender.py --host 192.168.56.1 --port 9999 --scenario normal --seconds 20 --rate 5

# DoS-подобный поток
python3 local_attack_sender.py --host 192.168.56.1 --port 9999 --scenario dos --seconds 15 --rate 6

# Recon / скан (поля unique_dst_ports для эвристики)
python3 local_attack_sender.py --host 192.168.56.1 --port 9999 --scenario scan --seconds 15 --rate 5
```

Параметры:

| Параметр | Значение |
|----------|----------|
| `--host` | IP Windows с IDS |
| `--port` | `9999` (или из config.yaml) |
| `--scenario` | `normal`, `dos`, `scan` |
| `--seconds` | Длительность отправки |
| `--rate` | Событий в секунду |

В ленте IDS (Windows) должны появиться классы вроде **Normal**, **DoS**, **Reconnaissance** (движок `flow_heuristic`).

---

### 4.2. Реальные атаки + Zeek (рекомендуется для отчёта)

#### На Kali — установка Zeek

```bash
sudo apt install -y zeek
```

#### Захват на интерфейсе (пример `eth0`)

```bash
sudo zeek -i eth0
# логи появятся в текущей директории, conn.log
```

#### В другом терминале Kali — пересылка в IDS

```bash
cd ~/ids-tools
python3 zeek_to_ids_sender.py --ids-host 192.168.56.1 --ids-port 9999 --conn-log ./conn.log
```

#### Примеры команд атак (на Kali, **только в своей лаборатории**)

Замените `TARGET_IP` на IP жертвы (Metasploitable / тестовый хост).

```bash
# Reconnaissance — скан портов
nmap -sS -p- TARGET_IP

# DoS-подобная нагрузка (осторожно, только на разрешённой мишени)
hping3 -S -p 80 --flood TARGET_IP

# Fuzzers / HTTP — простой фаззинг
ffuf -u http://TARGET_IP/FUZZ -w /usr/share/wordlists/dirb/common.txt -t 20

# Exploits — только если разрешено в лабе (пример Metasploit)
# msfconsole -q -x "use auxiliary/scanner/ssh/ssh_version; set RHOSTS TARGET_IP; run"
```

Zeek превратит реальные соединения в `conn.log`, скрипт `zeek_to_ids_sender.py` отправит flow-события на IDS.

---

### 4.3. Ручная отправка одного JSON (отладка)

На Kali:

```bash
python3 -c "
import json, socket
ev = {
  '__schema': 'flow_v1',
  'srcip': '10.0.0.5',
  'dstip': '172.16.0.10',
  'dst_port': 80,
  'proto': 'udp',
  'service': 'http',
  'dur': 1.0,
  'spkts': 3000,
  'dpkts': 100,
  'sbytes': 4000000,
  'dbytes': 50000
}
s = socket.socket()
s.connect(('192.168.56.1', 9999))
s.sendall((json.dumps(ev) + '\n').encode())
s.close()
"
```

---

## 5. Формат события (flow_v1)

Минимально полезные поля для движка `flow_heuristic`:

```json
{
  "__schema": "flow_v1",
  "srcip": "10.0.0.1",
  "dstip": "172.16.0.1",
  "dst_port": 80,
  "proto": "tcp",
  "service": "http",
  "dur": 1.2,
  "spkts": 100,
  "dpkts": 50,
  "sbytes": 50000,
  "dbytes": 12000,
  "unique_dst_ports": 0,
  "unique_dst_hosts": 0,
  "flags_syn": 0,
  "flags_ack": 0
}
```

Для **ml_unsw** нужны колонки как в UNSW CSV (режим `dataset` / полный replay, не обязателен для VM-socket).

---

## 6. Порядок действий (чеклист)

| Шаг | Где | Действие |
|-----|-----|----------|
| 1 | Windows | `python -m src` → Мониторинг → **Сокет Kali → IDS** → **Старт** |
| 2 | Kali | `ping` IP Windows |
| 3 | Kali | `python3 local_attack_sender.py --host <IP_WIN> --scenario dos ...` |
| 4 | Windows | Проверить ленту IDS: класс, риск, приоритет |
| 5 | Kali (опц.) | Zeek + nmap/hping + `zeek_to_ids_sender.py` |

---

## 7. Устранение неполадок

| Симптом | Решение |
|---------|---------|
| Connection refused | IDS не запущен или не нажат **Старт**; неверный IP/порт |
| Нет событий в ленте | Проверить firewall Windows на 9999 |
| Только Normal | Слабые признаки в JSON — используйте `--scenario dos/scan` или Zeek после реальной атаки |
| Обрыв после первого подключения | Перезапустите **Старт** на IDS; `KaliSocketSource` принимает одно соединение — для нового прогона переподключите sender |

---

## 8. Связь с остальным проектом

- Карта всего функционала: [PROJECT_MAP.md](PROJECT_MAP.md)
- Тест без VM: вкладка **Тестовый проход** или **Консоль разработчика** в `python -m src`
- Порт и движок: `config.yaml` → `realtime.kali_socket_port`, `engines_by_source.kali_vm`
