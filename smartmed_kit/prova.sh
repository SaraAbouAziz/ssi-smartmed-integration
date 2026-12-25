#!/usr/bin/env bash
# Prova completa: login su Keycloak, poi richiesta alla risorsa protetta di Django.
# Atteso: medico -> 200, ospite -> 403, senza token -> 401 o 403.
set -euo pipefail
BASE="${SMARTMED_HOME:-$HOME/smartmed}"
source "$BASE/client.env"
TOKEN_URL=http://localhost:8080/auth/realms/smartmed/protocol/openid-connect/token
API=http://localhost:8000/api/v1/logs/

for UTENTE in medico ospite; do
  TOKEN=$(curl -s "$TOKEN_URL" -d grant_type=password -d client_id="$CLIENT_ID" \
    -d client_secret="$CLIENT_SECRET" -d username="$UTENTE" -d password=prova \
    -d scope="openid email" | jq -r .access_token)
  echo -n "$UTENTE      -> "
  curl -s -w '  [HTTP %{http_code}]\n' -H "Authorization: Bearer $TOKEN" "$API"
done
echo -n "senza token -> "
curl -s -w '  [HTTP %{http_code}]\n' "$API"
