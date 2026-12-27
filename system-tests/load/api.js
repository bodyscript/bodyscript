// Load test (D30): what the mobile app asks for most, through Traefik, by many people at once.
//
//   docker run --rm -i --network host -v "$PWD/system-tests/load:/load" grafana/k6 run /load/api.js        (Linux)
//   docker run --rm -i -e API_URL=http://host.docker.internal:8000 \
//     -e TOKEN_URL=http://host.docker.internal:8080/realms/bodyscript/protocol/openid-connect/token \
//     -v "$PWD/system-tests/load:/load" grafana/k6 run /load/api.js                                         (macOS)
//
// Against the local stack by default. Uploads are left out on purpose: each one calls Gemini, which costs money and
// is rate limited, so the scan pipeline's own speed is measured with scripts/e2e_scan.py instead.
// Settings (environment): API_URL, TOKEN_URL, LOAD_USERNAME, LOAD_PASSWORD, PEAK_USERS (default 30).

import { check, group, sleep } from "k6";
import http from "k6/http";

const API = __ENV.API_URL || "http://localhost:8000";
const TOKEN_URL = __ENV.TOKEN_URL || "http://localhost:8080/realms/bodyscript/protocol/openid-connect/token";
// the demo account of the development realm (infra/compose/keycloak/bodyscript-realm.json)
const USERNAME = __ENV.LOAD_USERNAME || "demo@bodyscript.local";
const PASSWORD = __ENV.LOAD_PASSWORD || "demo-password-local";
const PEAK = Number(__ENV.PEAK_USERS || 30);

export const options = {
  scenarios: {
    app_users: {
      executor: "ramping-vus",
      stages: [
        { duration: "20s", target: Math.ceil(PEAK / 3) },
        { duration: "40s", target: PEAK },
        { duration: "40s", target: PEAK },
        { duration: "20s", target: 0 },
      ],
    },
  },
  // The bar a release has to clear (CX33: 4 vCPU, 8 GB, every service on one machine).
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500", "p(99)<1500"],
    "http_req_duration{screen:home}": ["p(95)<400"],
    checks: ["rate>0.99"],
  },
};

export function setup() {
  const response = http.post(TOKEN_URL, {
    grant_type: "password",
    client_id: "bodyscript-mobile",
    username: USERNAME,
    password: PASSWORD,
    scope: "openid",
  });
  check(response, { "signed in": (r) => r.status === 200 });
  return { token: response.json("access_token") };
}

function get(path, token, screen) {
  const response = http.get(`${API}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
    tags: { screen, name: path.split("?")[0] },
  });
  check(response, { [`${path.split("?")[0]} is 200`]: (r) => r.status === 200 });
  return response;
}

// One visit: open the app, look at progress, browse exercises, read notifications.
export default function ({ token }) {
  group("home", () => {
    get("/v1/profile/me", token, "home");
    get("/v1/scans?limit=20", token, "home");
    get("/v1/notifications?limit=20", token, "home");
  });
  sleep(1);
  group("progress", () => {
    get("/v1/progress/me", token, "progress");
  });
  sleep(1);
  group("exercises", () => {
    get("/v1/catalog/muscles", token, "exercises");
    const page = get("/v1/catalog/exercises?limit=20", token, "exercises");
    const first = page.json("items.0.id");
    if (first) get(`/v1/catalog/exercises/${first}`, token, "exercises");
  });
  sleep(Math.random() * 2 + 1);
}
