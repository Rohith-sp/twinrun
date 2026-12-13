#!/usr/bin/env bash
# Dedicated Ubuntu Docker VM; HTTP demo, not a multi-tenant hosting service.
set -Eeuo pipefail
umask 077
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ACTION="${1:-start}"
usage() {
  cat <<'EOF'
Usage: bash scripts/deploy.sh [--check|--status|--logs|--stop|--help]
Default: build sandbox + app images and start the HTTP demo (port 80).
First run prompts for a throwaway login password; username is demo.
Provider secrets: configure the root .env; never enter keys over HTTP.
--check    Validate prerequisites/config without building or starting services.
--status   Show services.
--logs     Show the last 80 lines of service logs (no follow).
--stop     Stop this stack; preserve evidence, cache and login.
Use TWINRUN_HTTP_PORT=8080 on first run to select another public port.
EOF
}
case "$ACTION" in
  --help|-h) usage; exit 0 ;;
  start|--check|--status|--logs|--stop) ;;
  *) usage >&2; exit 2 ;;
esac
fail() { printf 'Deployment: %s\n' "$*" >&2; exit 1; }
trap 'printf "Deployment stopped at line %s. Fix the error and rerun; existing data is preserved.\n" "$LINENO" >&2' ERR

SUDO=()
if [[ $EUID != 0 ]]; then SUDO=(sudo); fi
if ! command -v docker >/dev/null; then
  [[ "$ACTION" == start ]] || fail "Docker is not installed. Run this script without flags to install it on Ubuntu."
  grep -q '^ID=ubuntu$' /etc/os-release || fail "Auto-install supports Ubuntu only; install Docker Engine and Compose first."
  "${SUDO[@]}" apt-get update
  "${SUDO[@]}" apt-get install -y docker.io docker-compose-v2 curl ca-certificates
  "${SUDO[@]}" systemctl enable --now docker
fi
D=(docker)
if ! docker info >/dev/null 2>&1; then
  "${SUDO[@]}" docker info >/dev/null 2>&1 || fail "Docker is stopped or inaccessible. Run: sudo systemctl start docker"
  D=("${SUDO[@]}" docker)
fi
"${D[@]}" compose version >/dev/null || fail "Install the Docker Compose plugin before continuing."
C=("${D[@]}" compose --env-file "$ROOT/deploy/.env" -f "$ROOT/compose.demo.yaml")

if [[ ! -f .env && "$ACTION" == start ]]; then
  cp .env.example .env
  chmod 600 .env
  printf 'Created .env template. Recorded demo works without a model key; configure .env for live runs.\n'
fi
if [[ ! -f deploy/.env ]]; then
  [[ "$ACTION" == start ]] || fail "No deployment login yet. First run: bash scripts/deploy.sh"
  [[ -t 0 ]] || fail "First run requires an interactive terminal to choose the demo password."
  port="${TWINRUN_HTTP_PORT:-80}"
  [[ "$port" =~ ^[0-9]{1,5}$ ]] && ((10#$port >= 1 && 10#$port <= 65535)) || fail "Invalid TWINRUN_HTTP_PORT."
  read -r -s -p 'Choose a throwaway demo password (minimum 12 characters): ' password
  printf '\n'
  [[ ${#password} -ge 12 ]] || fail "Use at least 12 characters."
  read -r -s -p 'Confirm password: ' confirmation
  printf '\n'
  [[ "$password" == "$confirmation" ]] || fail "Passwords do not match."
  # Password goes through stdin, never command arguments, shell history or logs.
  hash="$(printf '%s' "$password" | "${D[@]}" run --rm -i caddy:2 caddy hash-password)"
  unset password confirmation
  # Single quotes protect bcrypt's $ characters from Compose interpolation.
  printf "DEMO_PASSWORD_HASH='%s'\nHTTP_PORT=%s\n" "$hash" "$port" > deploy/.env
  unset hash
fi
chmod 600 deploy/.env
if ! grep -q '^DEMO_REVIEW_TOKEN=' deploy/.env; then
  [[ "$ACTION" == start ]] || fail "Missing deployment review token. Run: bash scripts/deploy.sh"
  review_token="$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
  printf 'DEMO_REVIEW_TOKEN=%s\n' "$review_token" >> deploy/.env
  unset review_token
fi
if [[ -n "${TWINRUN_DOMAIN:-}" ]]; then
  [[ "$TWINRUN_DOMAIN" =~ ^[A-Za-z0-9.-]+$ ]] || fail "Invalid TWINRUN_DOMAIN."
  sed -i '/^SITE_ADDRESS=/d' deploy/.env
  printf 'SITE_ADDRESS=%s\n' "$TWINRUN_DOMAIN" >> deploy/.env
fi
"${C[@]}" config --quiet
case "$ACTION" in
  --check) printf 'Docker and Compose configuration OK. No services changed.\n'; exit 0 ;;
  --status) "${C[@]}" ps; exit ;;
  --logs) "${C[@]}" logs --tail=80; exit ;;
  --stop) "${C[@]}" down; exit ;;
esac

mkdir -p out .cache
"${SUDO[@]}" mkdir -p /var/tmp/twinrun
printf 'Building the execution sandbox and application. First build can take several minutes.\n'
"${D[@]}" build -t twinrun-runtime:local .
"${C[@]}" up -d --build --wait --wait-timeout 180

# Exercise the actual sibling-container boundary, not just an HTTP healthcheck.
"${C[@]}" exec -T backend python - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from twinrun.runner import Sandbox
with TemporaryDirectory(prefix="deploy-check-") as directory:
    root = Path(directory)
    root.chmod(0o755)
    (root / "check.py").write_text("print('sandbox-ok')\n")
    result = Sandbox().run(root, ["python", "check.py"])
    if result["status"] != "ok" or result["stdout"].strip() != "sandbox-ok":
        raise SystemExit("Sandbox smoke check failed: " + result.get("stderr", "")[-1000:])
print("Real Docker sandbox check passed.")
PY
"${C[@]}" ps
port="$(awk -F= '$1 == "HTTP_PORT" { print $2 }' deploy/.env)"
printf '\nReady: http://<VM_PUBLIC_IP>:%s/dashboard\nLogin: demo / the password you chose.\n' "$port"
printf 'Allow inbound TCP %s (and 443 if using a domain) in the VM security group. Ports 3000/8000 stay private.\n' "$port"
printf 'HTTP is unencrypted: do not submit provider keys or private data in the browser.\n'
printf 'For updates: git pull --ff-only && bash scripts/deploy.sh\n'
