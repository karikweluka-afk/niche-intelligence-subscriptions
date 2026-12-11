# Deployment guide

## Docker Compose (single-server deployment)

Requirements: Docker Engine and the Docker Compose plugin. Use a Linux server with a persistent disk. Do not expose the app ports directly to the public internet in production; put a TLS reverse proxy (Caddy, Nginx or Traefik) in front.

1. Clone this repository onto the server.
2. Copy the environment template: `cp .env.example .env`.
3. Replace every placeholder secret with a unique random value. Do not commit `.env`.
4. Create required directories:
   - Tourism BI: `mkdir -p data`
   - Digital Product Factory: `mkdir -p data assets`, then place approved product files in `assets/`.
   - Niche Intelligence: `mkdir -p data`
5. Start the service: `docker compose up -d --build`.
6. Check logs: `docker compose logs -f`.
7. Check health locally: `curl http://127.0.0.1:PORT/health` (Tourism 8000, Digital Products 8001, Niche Intelligence 8002).

Compose stores application data in named Docker volumes. Back up these volumes regularly and test restoring them. Keep product files in the read-only `assets/` mount for the Digital Product Factory.

## Before internet-facing production

- Configure HTTPS and a domain at the reverse proxy.
- Restrict inbound ports to the reverse proxy; do not expose SQLite or Docker management.
- Set strong unique secrets in each `.env`; rotate them if exposed.
- Use a firewall and outbound network policy. The Tourism BI and RSS fetchers accept URLs, so application-level DNS checks alone cannot fully prevent DNS rebinding or routing changes; enforce egress restrictions at the network layer.
- Add user authentication, per-customer tenant isolation, rate limits and audit logging before accepting customer accounts.
- Use managed object storage and a backup policy for valuable digital assets.
- Configure real payment-provider signature verification and email delivery before charging customers.
- Monitor disk usage, errors, backup completion and service availability.

## Current deployment scope

These compose files are suitable for a controlled single-server pilot. They are not a multi-tenant, high-availability production architecture. No domain, server, payment account, email provider or cloud account is provisioned by this repository.
