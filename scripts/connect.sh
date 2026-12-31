#!/bin/bash
# Connects an outside service: asks for its key, saves it in .env and restarts.
# Use it as "gos connect" for the list, or "gos connect telegram" for one of them.
set -euo pipefail

SETTINGS=${GOS_SETTINGS_FILE:-.env}

# name | what it gives | settings, where "!" hides what is typed and "=" has a value already
SERVICES='
telegram|alerts in Telegram|GOS_TELEGRAM_BOT_TOKEN!
email|alerts by email, and links for forgotten passwords|GOS_SMTP_HOST GOS_SMTP_USER GOS_SMTP_PASSWORD! GOS_EMAIL_FROM
ebay|what is for sale on eBay now|GOS_EBAY_CLIENT_ID GOS_EBAY_CLIENT_SECRET!
ebay-sold|sold items, only after eBay approved your account for them|GOS_EBAY_SOLD=true
psa|checking PSA certificates|GOS_PSA_TOKEN!
pricecharting|estimates by PriceCharting, with a paid subscription|GOS_PRICECHARTING_TOKEN!
prices|estimated prices from TCGplayer and Cardmarket|GOS_PRICE_PROVIDERS=tcgcsv,cardmarket
graded-sales|what PSA 9 and PSA 10 cards sold for, from Assetra and OnePrice|GOS_GRADED_SALES=assetra,oneprice
market-sales|single sales of raw Pokemon cards, from PokeInvest with a free key|GOS_MARKET_SALES=pokeinvest GOS_MARKET_SALES_KEY!
assistant|the assistant, which costs money for each question|GOS_ASSISTANT_API_KEY!
backup|an encrypted copy of the backups in a bucket|GOS_OFFSITE_REPOSITORY GOS_OFFSITE_KEY_ID GOS_OFFSITE_KEY!
photos|photos in a bucket instead of on this server|GOS_PHOTO_BUCKET GOS_S3_ENDPOINT GOS_S3_KEY_ID GOS_S3_KEY!
'

fail() {
  echo "$1" >&2
  exit 1
}

value_of() { # setting
  sed -n "s/^$1=//p" "$SETTINGS" | tail -n 1
}

list() {
  local name gives settings first state
  echo "Use: gos connect NAME"
  while IFS='|' read -r name gives settings; do
    [ -n "$name" ] || continue
    first=${settings%%[=! ]*}
    state="not connected"
    if [ -n "$(value_of "$first")" ]; then state="connected"; fi
    printf '  %-14s %-14s %s\n' "$name" "$state" "$gives"
  done <<< "$SERVICES"
}

save() { # setting, value
  # Nothing in single quotes has a special meaning to docker compose, except the quote.
  case $2 in *\'*) fail "A value with the sign ' cannot be saved. Nothing was changed." ;; esac
  grep -v "^$1=" "$NEW" > "$NEW.next" || true
  if [ -n "$2" ]; then printf "%s='%s'\n" "$1" "$2" >> "$NEW.next"; fi
  cat "$NEW.next" > "$NEW"
}

connect() { # settings
  local setting name value
  NEW=$(mktemp -d)/env
  trap 'rm -rf "$(dirname "$NEW")"' EXIT
  cat "$SETTINGS" > "$NEW"
  for setting in $1; do
    name=${setting%%[=!]*}
    case $setting in
      *=*) value=${setting#*=} ;;
      *!)
        read -rsp "$name (nothing shows while you paste it): " value
        echo
        ;;
      *) read -rp "$name: " value ;;
    esac
    # Pasted text often brings spaces along.
    value=$(sed 's/^[[:space:]]*//; s/[[:space:]]*$//' <<< "$value")
    [ -n "$value" ] || fail "Empty. Nothing was changed."
    save "$name" "$value"
  done
  # Written into the same file, so that only root can still read it.
  cat "$NEW" > "$SETTINGS"
}

[ -f "$SETTINGS" ] || fail "$SETTINGS is missing. Install first."
if [ $# = 0 ]; then
  list
  exit
fi
line=$(grep "^$1|" <<< "$SERVICES") || {
  list >&2
  fail "There is nothing called $1."
}
connect "${line##*|}"
echo "Saved. Restarting..."
gos up --detach --wait
echo "Done. The System page of the application shows whether it works."
