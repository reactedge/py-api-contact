#!/usr/bin/env bash
set -euo pipefail
umask 077

api_dir=$1
release_dir=$2
service=reactedge-contact-api
current="$api_dir/current"
launcher="$api_dir/run.sh"
export PATH="$HOME/.local/bin:$PATH"

fail() { echo "$*" >&2; exit 1; }

[[ $(id -u) != 0 ]] || fail "Deploy as a non-root service user"
[[ "$release_dir" == "$api_dir/releases/"* && -d "$release_dir" ]] || fail "Invalid release path"
[[ -r "$api_dir/.env" ]] || fail "Missing server-side .env"
for tool in uv pm2 curl python3 ss; do
    command -v "$tool" >/dev/null || fail "Required server tool is missing: $tool"
done

previous=""
if [[ -L "$current" ]]; then
    previous=$(readlink -f "$current")
    [[ "$previous" == "$api_dir/releases/"* && -d "$previous" ]] || fail "Invalid previous release"
elif [[ -e "$current" ]]; then
    fail "Expected current to be a release symlink"
fi

existing=false
if pm2 describe "$service" >/dev/null 2>&1; then
    [[ -n "$previous" && -f "$launcher" ]] || fail "Existing PM2 service is not managed by this deployment"
    pm2 jlist | python3 -c 'import json, sys; entries = [p for p in json.load(sys.stdin) if p.get("name") == sys.argv[1]]; sys.exit(0 if len(entries) == 1 and entries[0]["pm2_env"]["pm_exec_path"] == sys.argv[2] else 1)' "$service" "$launcher" ||
        fail "Existing PM2 process belongs to a different launcher"
    existing=true
fi

# Build in a new directory without changing the running service or shared credentials.
cd "$release_dir"
ln -s "$api_dir/.env" .env
UV_PROJECT_ENVIRONMENT="$release_dir/.venv" uv sync --frozen --no-dev --no-editable --python 3.13
read -r port prefix < <(.venv/bin/python - <<'PY'
from contactus.config import Settings
from contactus.main import create_app

settings = Settings()
if settings.host != "127.0.0.1":
    raise SystemExit("Deployment requires HOST=127.0.0.1")
if not settings.contact_submissions_db.is_absolute():
    raise SystemExit("Deployment requires an absolute CONTACT_SUBMISSIONS_DB")
create_app(settings)
print(settings.port, settings.service_prefix or "-")
PY
)
[[ "$prefix" == "-" ]] && prefix=""
if ! $existing; then
    listening=$(ss -H -ltn "sport = :$port")
    [[ -z "$listening" ]] || fail "Port $port is already in use"
fi

if [[ -e "$launcher" ]]; then
    cmp -s "$release_dir/deploy/run.sh" "$launcher" || fail "Launcher changed; review before replacing"
else
    install -m 700 "$release_dir/deploy/run.sh" "$launcher"
fi

activate() {
    ln -s "$1" "$current.next.$$" && mv -Tf "$current.next.$$" "$current"
}

start_service() {
    if $existing; then
        pm2 restart "$service" --update-env
    else
        pm2 start "$launcher" --name "$service" --interpreter bash --cwd "$api_dir"
    fi
}

wait_ready() {
    for attempt in {1..15}; do
        if curl -fsS --max-time 8 "http://127.0.0.1:${port}${prefix}/status" |
            python3 -c 'import json, sys; assert json.load(sys.stdin) == {"status": "ok"}' 2>/dev/null; then
            return 0
        fi
        sleep 2
    done
    return 1
}

rollback() {
    echo "Deployment failed; restoring previous release" >&2
    if [[ -n "$previous" ]]; then
        activate "$previous" || return 1
        if $existing; then
            pm2 restart "$service" --update-env && wait_ready || return 1
        else
            pm2 delete "$service" >/dev/null 2>&1 || true
        fi
    else
        pm2 delete "$service" >/dev/null 2>&1 || true
        unlink "$current" || return 1
    fi
}

activate "$release_dir"
if start_service && wait_ready && pm2 save; then
    echo "Contact API deployed successfully"
else
    rollback || echo "Rollback failed; inspect PM2 and the current symlink" >&2
    exit 1
fi
