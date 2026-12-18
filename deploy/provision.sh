#!/bin/bash
# Optional one-time Linux host provisioning. Operator runs as root on a clean host.
set -euo pipefail
test "$(id -u)" = 0
test ! -e /etc/paperdesk/roles.json
test ! -e /opt/paperdesk
test -f campaign/roles.example.json
command -v setfacl >/dev/null
for role in operator research collector validator execution; do
    if id "paper-$role" >/dev/null 2>&1; then
        echo "Refusing to reuse an existing identity: paper-$role" >&2
        exit 1
    fi
done
install -d -m 755 /etc/paperdesk /opt/paperdesk /var/lib/paperdesk
for role in operator research collector validator execution; do
    useradd --system --user-group --home-dir "/var/lib/paperdesk/$role" --shell /usr/sbin/nologin "paper-$role"
    install -d -m 700 -o "paper-$role" -g "paper-$role" "/var/lib/paperdesk/$role"
done
for module in desk campaign; do
    install -d -m 755 "/opt/paperdesk/$module"
    install -m 644 "$module"/*.py "/opt/paperdesk/$module/"
done
install -m 644 campaign/power.c /opt/paperdesk/campaign/
install -m 644 deploy/publish.py /opt/paperdesk/
python3 - <<'PY'
import json,pwd,pathlib
cfg=json.loads(pathlib.Path('campaign/roles.example.json').read_text())
for key in ('operator','research','collector','validator','execution'):
    cfg[key]=pwd.getpwnam('paper-'+key).pw_uid
with open('/etc/paperdesk/roles.json','x') as file:
    json.dump(cfg,file)
PY
chmod 644 /etc/paperdesk/roles.json
install -o paper-operator -g paper-operator -m 600 campaign/policy.example.json /var/lib/paperdesk/operator/policy.json
cd /var/lib/paperdesk
setfacl -m u:paper-collector:x,u:paper-research:x,u:paper-validator:x,u:paper-execution:x operator
setfacl -m u:paper-collector:r,u:paper-research:r,u:paper-validator:r,u:paper-execution:r operator/policy.json
setfacl -m u:paper-execution:x validator
setfacl -m u:paper-validator:x,u:paper-research:x,u:paper-execution:x,u:paper-operator:x collector
echo 'Installed. Capture remains disabled. No services started.'
