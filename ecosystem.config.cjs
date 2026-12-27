// Environment, credentials, and the SQLite database are configured on the host.
// Each release has its own virtualenv; no Next.js proxy is involved.
module.exports = {
  apps: [{
    name: "reactedge-contact-api",
    cwd: __dirname,
    script: ".venv/bin/contact-api",
    interpreter: "none",
    autorestart: true,
    min_uptime: "10s",
    max_restarts: 10,
  }],
};
