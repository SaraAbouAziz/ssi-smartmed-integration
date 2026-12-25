#!/usr/bin/env bash
# Crea in Keycloak tutto quello che serve a SmartMed:
#   realm "smartmed", client "smartmed-app", risorsa /api/v1/logs/ con scope "read",
#   un utente autorizzato e uno no.
# Poi scrive i valori giusti in django_app/smartmed_app/settings.py.
# Si lancia UNA volta, con Keycloak gia' avviato.
set -euo pipefail

BASE="${SMARTMED_HOME:-$HOME/smartmed}"
KC="$BASE/keycloak-21.1.2"
SETTINGS="$BASE/smartmed-mvp/django_app/smartmed_app/settings.py"
URL=http://localhost:8080/auth
REALM=smartmed
CLIENT=smartmed-app

kcadm() { "$KC/bin/kcadm.sh" "$@" --config "$BASE/.kcadm.config"; }

echo "1/5 accesso come admin"
kcadm config credentials --server "$URL" --realm master \
  --user "${KEYCLOAK_ADMIN:-admin}" --password "${KEYCLOAK_ADMIN_PASSWORD:-admin}"

echo "2/5 realm $REALM"
kcadm create realms -s realm=$REALM -s enabled=true

echo "3/5 client $CLIENT"
ID=$(kcadm create clients -r $REALM -i \
  -s clientId=$CLIENT -s enabled=true -s publicClient=false \
  -s serviceAccountsEnabled=true -s authorizationServicesEnabled=true \
  -s directAccessGrantsEnabled=true -s standardFlowEnabled=true \
  -s 'redirectUris=["http://localhost:8000/*"]')
SECRET=$(kcadm get "clients/$ID/client-secret" -r $REALM | jq -r .value)

echo "4/5 risorsa protetta /api/v1/logs/ (scope read)"
kcadm create "clients/$ID/authz/resource-server/scope" -r $REALM -s name=read
kcadm create "clients/$ID/authz/resource-server/resource" -r $REALM \
  -s name=/api/v1/logs/ -s 'uris=["/api/v1/logs/"]' -s 'scopes=[{"name":"read"}]' > /dev/null

echo "5/5 utenti di prova (password: prova)"
for RIGA in "medico medico@midiacom.uff.br" "ospite ospite@example.com"; do
  read -r UTENTE EMAIL <<< "$RIGA"
  kcadm create users -r $REALM -s username="$UTENTE" -s email="$EMAIL" \
    -s firstName="$UTENTE" -s lastName=Prova -s emailVerified=true -s enabled=true
  kcadm set-password -r $REALM --username "$UTENTE" --new-password prova
done

sed -i -e "s/YOUR_CLIENT_ID/$CLIENT/g" -e "s/YOUR_REALM/$REALM/g" \
       -e "s/YOUR_CLIENT_SECRET/$SECRET/g" "$SETTINGS"
printf 'CLIENT_ID=%s\nCLIENT_SECRET=%s\n' "$CLIENT" "$SECRET" > "$BASE/client.env"
chmod 600 "$BASE/client.env"
echo "Fatto. Aggiornato settings.py di Django; segreto salvato in $BASE/client.env"
