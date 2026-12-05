# Security baseline

This document describes the minimum security expectations for infra-lab. It is a working baseline, not a certification or a claim that the current deployment is production-secure.

## Data classification

Treat the following as private by default:
- API keys, bot tokens, passwords, private keys and certificates.
- Personal prompts and persona files.
- Telegram exports, message histories, style examples and chat databases.
- Application databases, persistent volumes, backups and logs that may contain personal data.
- Host-specific configuration, private IP inventories and access details.

Keep private data out of Git, Docker build contexts, issue comments, CI logs and public screenshots. Commit sanitized templates only.

## Default access policy

- Bind administrative interfaces to loopback or a private network unless public access is explicitly required.
- Do not expose databases, Docker API/socket, Prometheus or Grafana directly to the public internet.
- Prefer VPN/private access for administration.
- Apply least privilege to Linux users, containers, API tokens and service-to-service connections.
- Do not run application containers as root when this can reasonably be avoided.
- Drop Linux capabilities, enable no-new-privileges and use read-only root filesystems where compatible.
- Set resource and process limits for long-running services.
- Keep persistent data in explicit volumes and document backup/restore.

## Secrets

- Local `.env` files must remain untracked and should have restrictive filesystem permissions.
- Prefer separate credentials per service and environment.
- Do not reuse passwords between Grafana, PostgreSQL, host accounts and external providers.
- Rotate any credential that may have entered Git history, logs, screenshots or a public artifact.
- Later, evaluate SOPS + age, systemd credentials or Docker secrets according to the actual deployment model.

## Images and dependencies

- Use explicit image versions; move critical production images to immutable digests.
- Review dependency updates before deployment.
- Add image/dependency scanning and SBOM generation for important services.
- Do not mount the Docker socket into application containers unless the service has a reviewed, unavoidable need.

## Backups and incident response

- Encrypt off-host backups.
- Monitor backup success and age.
- Perform restore tests; a backup that has never been restored is unverified.
- For suspected exposure: stop further publication, revoke/rotate affected credentials, inspect access, preserve relevant evidence, and assess whether Git history or artifacts need cleanup.
- Deleting a file in a later commit does not remove it from earlier Git history.

## Review checklist

Before adding or changing a long-running service, check:
- [ ] Which ports listen, and on which interfaces?
- [ ] Which users and capabilities does it need?
- [ ] Which networks and services can it reach?
- [ ] Where are secrets stored and how are they injected?
- [ ] What persistent data does it create?
- [ ] How is that data backed up and restored?
- [ ] What happens when the service or host restarts?
- [ ] How are health, errors and resource usage observed?
- [ ] How is it updated and rolled back?
- [ ] What is the blast radius if it is compromised?
