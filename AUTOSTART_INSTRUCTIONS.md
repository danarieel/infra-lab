# Personal WSL auto-start notes

This file documents one local WSL deployment, not a portable part of the project. The systemd unit `infra-lab.service` and Windows scheduled task are machine-specific and are not shipped in this repository. Adjust paths, distribution name and service user before using these notes.

## Start the stack manually

From the repository root inside WSL:

```bash
docker compose up -d
docker compose ps
```

## Optional systemd integration

If you have created a local `infra-lab.service` that runs `docker compose up -d` from this checkout, enable it with:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now infra-lab.service
systemctl status infra-lab.service
```

The service must point to the actual repository path and run as a user that can access Docker.

## Optional Windows Task Scheduler integration

WSL distributions are registered per Windows user. Configure the task to run in that user's context rather than assuming the `SYSTEM` account can access the same distribution. A logon trigger is generally more suitable than a machine-startup trigger for a user-owned WSL environment.

## Troubleshooting

```bash
docker compose ps
docker compose logs --tail=100
journalctl -u infra-lab.service -n 100 --no-pager
```
