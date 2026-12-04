# Автозапуск infra-lab при загрузке системы

## Что уже сделано

1. ✅ Создан systemd сервис: `/etc/systemd/system/infra-lab.service`
2. ✅ WSL настроен с `systemd=true` в `/etc/wsl.conf`
3. ⏳ Осталось выполнить команды от имени sudo

## Команды для выполнения вручную

```bash
# Включить и запустить сервис infra-lab
sudo systemctl enable infra-lab.service
sudo systemctl start infra-lab.service

# Проверить статус
systemctl status infra-lab.service
```

## Настройка автозапуска WSL в Windows

Выполните в PowerShell от имени администратора:

```powershell
# Создает задачу в планировщике для автозапуска WSL при загрузке Windows
$action = New-ScheduledTaskAction -Execute 'wsl.exe' -Argument '-d Ubuntu -e true'
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -Action $action -Trigger $trigger -Principal $principal -TaskName 'WSL Auto-Start Ubuntu' -Description 'Starts WSL Ubuntu distribution on system startup' -Force
```

## Проверка после перезагрузки

```bash
# После перезагрузки Windows -> WSL -> infra-lab
# Проверить, что контейнеры запущены
docker compose ps

# Проверить логи infra-lab
journalctl -u infra-lab.service -f
```

## Что запускается

При загрузке:
1. Windows запускает WSL (через Scheduled Task)
2. WSL запускает systemd (systemd=true в /etc/wsl.conf)
3. systemd запускает infra-lab.service
4. infra-lab.service делает `docker compose up -d` в `/home/qbd/projects/infra-lab`
5. Поднимаются контейнеры: nginx, prometheus, grafana, alertmanager, db, node_exporter, postgres_exporter
6. Опционально (профиль bot): tg-autoreply

## Команды управления

```bash
# Остановить
sudo systemctl stop infra-lab.service

# Перезапустить
sudo systemctl restart infra-lab.service

# Логи
journalctl -u infra-lab.service -f

# Статус контейнеров
docker compose ps
```
