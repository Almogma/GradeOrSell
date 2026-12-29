#!/bin/bash
# Installs GradeOrSell on a fresh Ubuntu or Debian server, or finishes an interrupted
# installation: running it again is safe. It asks for the address and the first account.
#   curl -fsSLO https://raw.githubusercontent.com/Almogma/GradeOrSell/main/scripts/install-server.sh
#   sudo bash install-server.sh
# See docs/DEPLOYMENT.md.
set -euo pipefail

REPOSITORY=${GOS_REPOSITORY:-https://github.com/Almogma/GradeOrSell.git}
BRANCH=${GOS_BRANCH:-main}
DIRECTORY=/opt/gradeorsell
BACKUPS=/srv/gradeorsell/backups
MOVES=""

step() { printf '\n==> %s\n' "$*"; }
fail() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

check_server() {
  [ "$(id -u)" = 0 ] || fail "Run it with sudo: sudo bash $0"
  [ -t 0 ] || fail "Run it in a terminal: it asks questions."
  # shellcheck disable=SC1091
  . /etc/os-release
  case $ID in ubuntu | debian) ;; *) fail "This needs Ubuntu or Debian, not $ID." ;; esac
}

# Another web server on the same machine would keep the application from starting.
check_ports() {
  local used
  if [ -n "$(docker ps -q --filter name=gradeorsell-proxy 2> /dev/null)" ]; then return; fi
  used=$(ss -Hltnp 'sport = :80 or sport = :443')
  if [ -n "$used" ]; then
    echo "$used"
    fail "Another program uses port 80 or 443, which the site needs. Remove it, then try again."
  fi
}

points_here() { # domain
  local address
  address=$(getent ahostsv4 "$1" | awk 'NR == 1 { print $1 }') || true
  if [ -z "$address" ]; then
    echo "$1 does not lead anywhere yet."
    return 1
  fi
  if ip -4 -o address | awk '{ split($4, a, "/"); print a[1] }' | grep -qxF "$address"; then
    return 0
  fi
  echo "$1 leads to $address, which is not an address of this server."
  echo "That is normal only where the provider gives the server a private address."
  local answer
  read -rp "Continue anyway? [y/N] " answer
  [[ $answer == [yY]* ]]
}

ask_settings() {
  DOMAIN=""
  PRICES=""
  GRADED=""
  if [ -f "$DIRECTORY/.env" ]; then
    DOMAIN=$(sed -n 's/^GOS_DOMAIN=//p' "$DIRECTORY/.env")
    echo "Keeping the existing settings for $DOMAIN."
    return
  fi
  while true; do
    read -rp "Address of the site, such as cards.example.com: " DOMAIN
    DOMAIN=${DOMAIN#http*://}
    DOMAIN=${DOMAIN%%/*}
    DOMAIN=${DOMAIN,,}
    if [[ ! $DOMAIN =~ ^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]([a-z0-9-]*[a-z0-9])?$ ]]; then
      echo "That is not a valid address."
    elif points_here "$DOMAIN"; then
      break
    fi
  done
  local answer
  echo "Estimated prices, and what graded cards sold for, come from sources for personal use only."
  read -rp "Show them? [Y/n] " answer
  if [[ $answer != [nN]* ]]; then
    PRICES=tcgcsv,cardmarket
    GRADED=assetra,oneprice
  fi
}

apt_install() { apt-get -o DPkg::Lock::Timeout=600 install -y -q "$@"; }

install_packages() {
  export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a
  apt-get -o DPkg::Lock::Timeout=600 update -q
  apt_install ca-certificates curl git openssl ufw fail2ban unattended-upgrades
  printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' \
    > /etc/apt/apt.conf.d/20auto-upgrades
  if ! docker compose version > /dev/null 2>&1; then
    # shellcheck disable=SC1091
    . /etc/os-release
    install -d -m 755 /etc/apt/keyrings
    curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc]" \
      "https://download.docker.com/linux/$ID $VERSION_CODENAME stable" \
      > /etc/apt/sources.list.d/docker.list
    apt-get -o DPkg::Lock::Timeout=600 update -q
    apt_install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  fi
  systemctl enable --now docker fail2ban
}

# Building the web application can need more than 4 GB for a moment.
add_swap() {
  if [ -n "$(swapon --show --noheadings)" ] || [ -e /swapfile ]; then return; fi
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile > /dev/null
  if swapon /swapfile; then
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
  else
    echo "This server does not allow swap space. Continuing without it."
    rm /swapfile
  fi
}

set_firewall() {
  local port ports
  # Every port that sign-in uses stays open, or the owner is locked out.
  ports=$(sshd -T 2> /dev/null | awk '$1 == "port" { print $2 }') || true
  for port in ${ports:-22} $(awk '{ print $4 }' <<< "${SSH_CONNECTION:-}"); do
    ufw allow "$port/tcp" > /dev/null
  done
  ufw allow 80/tcp > /dev/null
  ufw allow 443 > /dev/null
  ufw --force enable
}

get_code() {
  if [ -d "$DIRECTORY/.git" ]; then
    git -C "$DIRECTORY" pull --ff-only
  else
    git clone --branch "$BRANCH" "$REPOSITORY" "$DIRECTORY"
  fi
}

write_settings() {
  if [ -f "$DIRECTORY/.env" ]; then return; fi
  if docker volume inspect gradeorsell_postgres-data > /dev/null 2>&1; then
    fail "There is a database, but its passwords in $DIRECTORY/.env are gone. Restore that file."
  fi
  install -d -m 700 "$BACKUPS"
  # Set before any secret goes in. A umask is not enough: some servers have default access
  # rules on /opt that override it.
  install -m 600 /dev/null "$DIRECTORY/.env.partial"
  cat > "$DIRECTORY/.env.partial" << SETTINGS
GOS_DOMAIN=$DOMAIN
GOS_REGISTRATION_MODE=closed
GOS_PRICE_PROVIDERS=$PRICES
GOS_GRADED_SALES=$GRADED
GOS_OWNER_DB_PASSWORD=$(openssl rand -hex 32)
GOS_APP_DB_PASSWORD=$(openssl rand -hex 32)
GOS_SECRETS_KEY=$(openssl rand -hex 32)
GOS_BACKUP_DIR=$BACKUPS
GOS_IPV6=$([ -d /proc/sys/net/ipv6 ] && echo true || echo false)
GOS_OFFSITE_PASSWORD=$(openssl rand -hex 32)
SETTINGS
  mv "$DIRECTORY/.env.partial" "$DIRECTORY/.env"
}

# "gos" runs docker compose with the right files, from any directory.
add_command() {
  cat > /usr/local/bin/gos << COMMAND
#!/bin/bash
set -euo pipefail
[ "\$(id -u)" = 0 ] || exec sudo "\$0" "\$@"
cd $DIRECTORY
gos() {
  docker compose -f docker-compose.yml \\
    -f infrastructure/deployment/docker-compose.production.yml --env-file .env "\$@"
}
if [ "\${1:-}" = update ]; then
  gos exec -T backup sh /backup-loop.sh once
  git pull --ff-only
  gos up --build --detach --wait
  docker image prune --force
elif [ "\${1:-}" = connect ]; then
  shift
  exec bash scripts/connect.sh "\$@"
elif [ "\${1:-}" = receive ]; then
  exec bash scripts/receive.sh
else
  gos "\$@"
fi
COMMAND
  chmod 755 /usr/local/bin/gos
}

create_account() {
  local users answer email name
  users=$(gos exec -T postgres psql -U gradeorsell_owner -d gradeorsell -At \
    -c 'SELECT count(*) FROM users')
  if [ "$users" != 0 ]; then return; fi
  step "Your account. Nobody else can create one."
  echo "If GradeOrSell already runs on your computer, its account can move here with the collection."
  read -rp "Move it from your computer? [y/N] " answer
  if [[ $answer == [yY]* ]]; then
    MOVES=yes
    return
  fi
  while true; do
    read -rp "Email: " email
    read -rp "Your name: " name
    echo "Choose a password of 12 characters or more. Nothing shows while you type it."
    if gos exec api python -m gradeorsell.cli create-user "$email" --name "$name" --admin; then
      break
    fi
    echo "That did not work. Try again."
  done
}

wait_for_https() {
  for _ in $(seq 24); do
    if curl -fsS -m 5 "https://$DOMAIN/api/health/ready" > /dev/null 2>&1; then
      return 0
    fi
    sleep 5
  done
  return 1
}

main() {
  check_server
  check_ports
  ask_settings
  step "Installing Docker, a firewall and automatic security updates"
  install_packages
  add_swap
  set_firewall
  step "Fetching GradeOrSell"
  get_code
  write_settings
  add_command
  step "Building and starting. This takes several minutes."
  gos up --build --detach --wait
  create_account
  step "Checking https://$DOMAIN"
  if wait_for_https; then
    step "Ready: https://$DOMAIN"
  else
    echo "It does not answer over HTTPS yet. Check that $DOMAIN leads to this server and that"
    echo "ports 80 and 443 are open at the provider. Then look at: gos logs --tail 50 proxy"
  fi
  if [ -n "$MOVES" ]; then
    echo "Next, on your computer: stop GradeOrSell and run \"GradeOrSell: move to a server\"."
  fi
  echo "To connect Telegram, email, eBay and others: gos connect"
  echo "To update later: gos update"
  echo "Keep a copy of $DIRECTORY/.env somewhere safe, away from this server."
}

# Everything is in functions, so a download that was cut short runs nothing.
main "$@"
