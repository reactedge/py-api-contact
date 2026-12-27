#!/usr/bin/env bash
set -euo pipefail

api_dir=${1:?API directory required}
release_dir=${2:?Release directory required}
process=reactedge-contact-api
export PATH="$HOME/.local/bin:$PATH"

test "$(id -u)" -ne 0
test -r "$api_dir/.env" || { echo "Missing server-side .env" >&2; exit 1; }
test -f "$release_dir/pyproject.toml"
command -v uv >/dev/null || { echo "uv must be installed on deployment host" >&2; exit 1; }
command -v pm2 >/dev/null || { echo "pm2 must be installed on deployment host" >&2; exit 1; }

# Each release has its own virtualenv. Credentials and SQLite remain outside releases.
ln -s "$api_dir/.env" "$release_dir/.env"
cd "$release_dir"
uv sync --frozen --no-dev --no-editable
read -r port prefix < <(.venv/bin/python -c 'from contactus.config import Settings; s=Settings(); print(s.port, s.service_prefix)')

previous=""
if test -L "$api_dir/current"; then
  previous=$(readlink -f "$api_dir/current")
fi

# Stable PM2 entry point: only the current symlink changes between releases.
cat > "$api_dir/run.sh" <<'RUN'
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/current"
exec .venv/bin/contact-api
RUN
chmod 700 "$api_dir/run.sh"

rollback() {
  echo "Activation or health check failed; restoring previous release" >&2
  if test -n "$previous"; then
    ln -sfn "$previous" "$api_dir/current.next"
    mv -Tf "$api_dir/current.next" "$api_dir/current"
    pm2 restart "$process" --update-env || true
  else
    pm2 delete "$process" || true
    rm -f "$api_dir/current"
  fi
}
trap rollback ERR

ln -sfn "$release_dir" "$api_dir/current.next"
mv -Tf "$api_dir/current.next" "$api_dir/current"

if pm2 describe "$process" >/dev/null 2>&1; then
  pm2 restart "$process" --update-env
else
  pm2 start "$api_dir/run.sh" --name "$process" --interpreter bash
fi

curl -fsS --retry 8 --retry-connrefused --retry-delay 2 "http://127.0.0.1:${port}${prefix}/status"
pm2 save
trap - ERR
echo "Activated $release_dir"
