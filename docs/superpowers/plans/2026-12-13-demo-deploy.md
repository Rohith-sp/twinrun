# JarvisLabs demo deployment

Goal: after pulling on an Ubuntu VM, `bash scripts/deploy.sh` builds and starts
the complete demo on public HTTP port 80. No domain, SSH tunnel or host venv.

Approved approach: Compose manages Next.js, FastAPI and an authenticated Caddy
proxy. Backend uses the host Docker daemon to launch the existing restricted
sandbox. Host and backend share the identical scratch path. This is a dedicated
demo VM, not multi-tenant infrastructure. HTTP credentials are unencrypted.

Alternatives: manual host services need more setup; managed application platforms
do not supply the Docker daemon the current runner requires.

## Tasks
- [x] Write deployment regression tests and observe failures.
- [x] Add explicit-copy backend/frontend Dockerfiles, Compose and Caddy config.
- [x] Add idempotent bootstrap/start/check/status/logs/stop script, preserving
  provider env and login credentials; never print provider keys.
- [x] Validate Compose, build images and smoke-test routing/auth and real sandbox.
- [x] Document VM pull/run steps, persistence and limitations; update status.

Review focus: existing secrets/keys excluded from images; correct sibling-container
mount paths; auth on API as well as UI; reruns preserve data/login; stopped daemon
and absent env produce actionable errors. Do not change user work in .gitignore.
Clearly tracking unavailable: identity login cannot reach its daemon.
