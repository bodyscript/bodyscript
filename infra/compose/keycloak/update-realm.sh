#!/usr/bin/env bash
# Brings an existing local realm up to date with bodyscript-realm.json without re-importing it
# (Keycloak only imports the file on first start, and a re-import would give the demo users new ids).
# Safe to run more than once:
#   docker compose -f infra/compose/docker-compose.yml exec -T keycloak bash < infra/compose/keycloak/update-realm.sh
set -euo pipefail

kc=/opt/keycloak/bin/kcadm.sh
$kc config credentials --server http://localhost:8080 --realm master \
  --user "${KC_BOOTSTRAP_ADMIN_USERNAME}" --password "${KC_BOOTSTRAP_ADMIN_PASSWORD}" >/dev/null

client_uuid() {
  $kc get clients -r bodyscript -q clientId="$1" --fields id --format csv --noquotes | head -n1
}

# Admin portal: confidential client, its secret stays on the portal server (D40)
admin=$(client_uuid bodyscript-admin)
$kc update "clients/$admin" -r bodyscript \
  -s publicClient=false -s clientAuthenticatorType=client-secret -s secret=admin-portal-local
echo "bodyscript-admin is confidential"

# Service account for user management in the profile service (D41)
if [ -z "$(client_uuid bodyscript-user-admin)" ]; then
  $kc create clients -r bodyscript -s clientId=bodyscript-user-admin -s name="BodyScript user management" \
    -s enabled=true -s publicClient=false -s clientAuthenticatorType=client-secret -s secret=user-admin-local \
    -s standardFlowEnabled=false -s directAccessGrantsEnabled=false -s serviceAccountsEnabled=true >/dev/null
fi
$kc add-roles -r bodyscript --uusername service-account-bodyscript-user-admin \
  --cclientid realm-management --rolename view-users --rolename query-users --rolename manage-users
echo "bodyscript-user-admin service account ready"

# Password-reset emails go to Mailpit locally (http://localhost:8025)
$kc update realms/bodyscript -s 'smtpServer.host=mailpit' -s 'smtpServer.port=1025' \
  -s 'smtpServer.from=no-reply@bodyscript.local' -s 'smtpServer.fromDisplayName=BodyScript'
echo "mail goes to mailpit"

# BodyScript look for the sign-in and sign-up pages (themes/bodyscript, mounted by docker-compose.yml)
$kc update realms/bodyscript -s loginTheme=bodyscript
echo "sign-in pages use the bodyscript theme"

# Sign-up asks for the name first, then email and password (same profile as the realm file)
# shellcheck disable=SC2016  # ${firstName} and the like are Keycloak's label keys, kept literally
printf '%s' '{"attributes":[{"name":"firstName","displayName":"${firstName}","validations":{"length":{"max":255},"person-name-prohibited-characters":{}},"required":{"roles":["user"]},"permissions":{"view":["admin","user"],"edit":["admin","user"]},"multivalued":false},{"name":"lastName","displayName":"${lastName}","validations":{"length":{"max":255},"person-name-prohibited-characters":{}},"required":{"roles":["user"]},"permissions":{"view":["admin","user"],"edit":["admin","user"]},"multivalued":false},{"name":"username","displayName":"${username}","validations":{"length":{"min":3,"max":255},"username-prohibited-characters":{},"up-username-not-idn-homograph":{}},"permissions":{"view":["admin","user"],"edit":["admin","user"]},"multivalued":false},{"name":"email","displayName":"${email}","validations":{"email":{},"length":{"max":255}},"required":{"roles":["user"]},"permissions":{"view":["admin","user"],"edit":["admin","user"]},"multivalued":false}],"groups":[{"name":"user-metadata","displayHeader":"User metadata","displayDescription":"Attributes, which refer to user metadata"}]}' > /tmp/bodyscript-user-profile.json
$kc update users/profile -r bodyscript -f /tmp/bodyscript-user-profile.json >/dev/null
rm -f /tmp/bodyscript-user-profile.json
echo "sign-up asks for the name first"
