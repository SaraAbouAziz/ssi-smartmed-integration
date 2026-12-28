#!/usr/bin/env python3
"""Runs the whole SSI v3 + SmartMed test, with live logs and attack tests.

python3 automazione_ssi.py         start everything and run the test
python3 automazione_ssi.py stop    switch everything off, keeping all the data
"""
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

# ---------- Folders ----------
ROOT = Path.home() / "ssi-smartmed-integration"
SSI = ROOT / "ssi"
STATE = SSI / "stato"
LOGS = SSI / "logs"
KIT = ROOT / "smartmed_kit"
VON = SSI / "von-network"
CORE = SSI / "ssi-blockchain-core"

# ---------- Addresses ----------
LEDGER = "http://localhost:9000"
ISSUER = "http://localhost:8021"
HOLDER = "http://localhost:8031"
VERIFIER = "http://localhost:8041"
BRIDGE = "http://localhost:9090/verifyEmail"
KEYCLOAK = "http://localhost:8080/auth"
REALM = KEYCLOAK + "/realms/smartmed"
ADMIN = KEYCLOAK + "/admin/realms/smartmed"
TOKENS = REALM + "/protocol/openid-connect/token"
API = "http://localhost:8000/api/v1/logs/"
PORTS = {9000: "VON", 8021: "Issuer", 8031: "Holder", 8041: "Verifier",
         9090: "Bridge", 8080: "Keycloak", 8000: "Django"}

# ---------- Names and test data ----------
FABRIC = ["orderer.example.com", "peer0.org1.example.com", "peer0.org2.example.com"]
SERVICES = {"bridge": "ponte_fabric.py", "keycloak": "keycloak", "django": "manage.py"}
DOCTOR = {
    "first_name": "Alice", "last_name": "Rossi",
    "license_number": "MED-ITA-2026-889900",
    "issuing_authority": "National Health Ministry", "issue_date": "2026-01-15",
    "role": "Senior Physician", "specialization": "Cardiology",
    "clearance_level": "Level-3-High", "email": "medico@midiacom.uff.br",
}
GUEST = {
    "first_name": "Bob", "last_name": "Bianchi",
    "license_number": "MED-EXT-2026-000001",
    "issuing_authority": "National Health Ministry", "issue_date": "2026-02-10",
    "role": "Physician", "specialization": "Radiology",
    "clearance_level": "Level-1-Low", "email": "ospite@example.com",
}
NOBODY = "nessuno@midiacom.uff.br"
MAX_AGE, REVOCATION = 60, "off"
EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"

# ---------- Logs ----------
RUN_LOG = LOGS / time.strftime("run_%Y-%m-%d_%H-%M-%S.log")
FILTERS = {"keycloak": r"\[SSI\].*|Validating resource.*", "bridge": r"\[ponte\].*",
           "django": r'"GET .*'}


# ---------- Messages ----------
def write(text):
    print(text, flush=True)
    with open(RUN_LOG, "a") as file:
        file.write(text + "\n")


def clean(text):
    text = re.sub(r"\x1b\[[0-9;]*m", "", text).replace(str(Path.home()), "~")
    return re.sub(r"eyJ[\w-]+\.[\w-]+\.[\w-]*", "<token hidden>", text)


def title(text):
    write(f"\n{'=' * 70}\n{text}\n{'=' * 70}")


def say(tag, text):
    write(f"  {time.strftime('%H:%M:%S')} {'[' + tag + ']':<7}{clean(text)}")


def fail(text):
    say("FAIL", text)
    print(f"\n  The full log of this run is in {RUN_LOG}")
    sys.exit(1)


# ---------- Tools ----------
def save(name, data):
    (STATE / name).write_text(json.dumps(data, indent=2))


def load(name):
    file = STATE / name
    return json.loads(file.read_text()) if file.exists() else None


def run(command, folder=None, env=None):
    say("RUN", " ".join(str(part) for part in command))
    process = subprocess.Popen(command, cwd=folder, env=env, text=True, errors="replace",
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for line in process.stdout:
        if line.strip():
            say("LOG", "| " + line.rstrip())
    code = process.wait()
    if code != 0:
        fail(f"the command stopped with error code {code}")


def http(method, url, body=None, form=None, token=None, show=True):
    start = time.monotonic()
    status, answer = send(method, url, body, form, token)
    if show:
        address = urllib.parse.urlsplit(url)
        path = re.sub(r"([0-9a-f]{8})-[0-9a-f-]{27}", r"\1...", address.path)
        time_ms = round((time.monotonic() - start) * 1000)
        result = status if status else "no answer"
        say("HTTP", f"{PORTS[address.port]:<9}{method} {path} -> {result} ({time_ms} ms)")
    return status, answer


def send(method, url, body, form, token):
    headers = {}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            status, text = response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        status, text = error.code, error.read().decode()
    except OSError:
        return 0, None
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text


def api(method, url, body=None, form=None, token=None):
    status, answer = http(method, url, body, form, token)
    if status not in (200, 201, 202, 204):
        fail(f"{method} {url} answered {status}: {answer}")
    return answer


def wait_for(what, check, seconds):
    say("WAIT", f"{what} (max {seconds} seconds)")
    start = time.monotonic()
    next_message = 10
    while time.monotonic() - start < seconds:
        result = check()
        if result:
            say("OK", f"done after {time.monotonic() - start:.1f} seconds")
            return result
        if time.monotonic() - start > next_message:
            say("WAIT", f"still waiting, {next_message} seconds passed")
            next_message += 10
        time.sleep(0.5)
    fail(f"time is over: {what}. Read the files in {LOGS}")


def port_open(port):
    with socket.socket() as test:
        test.settimeout(1)
        return test.connect_ex(("127.0.0.1", port)) == 0


def log_sizes():
    files = {name: LOGS / f"{name}.log" for name in FILTERS}
    return {name: file.stat().st_size for name, file in files.items() if file.exists()}


def show_logs(before):
    time.sleep(0.5)
    for name, size in before.items():
        with open(LOGS / f"{name}.log", errors="replace") as file:
            file.seek(size)
            for line in re.findall(FILTERS[name], file.read()):
                say("LOG", f"{name:<9}| {line}")


def read_env(file):
    command = ["bash", "-c", 'set -a; source "$1"; env -0', "bash", str(file)]
    text = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    return dict(line.split("=", 1) for line in text.split("\0") if "=" in line)


def clone(url, folder, branch=None):
    if folder.exists():
        say("SKIP", f"{folder.name} is already downloaded")
        return
    options = ["--branch", branch] if branch else []
    run(["git", "clone", *options, url, str(folder)])
    say("OK", f"{folder.name} downloaded")


# ---------- Step 0 ----------
def check_machine():
    title("STEP 0 - Check the machine")
    for program in ("git", "docker", "bash", "curl", "jq"):
        if shutil.which(program) is None:
            fail(f"the program '{program}' is not installed")
    say("OK", "git, docker, bash, curl and jq are installed")
    for name in ("smartmed.env", "client.env", "ponte_fabric.py"):
        if not (KIT / name).exists():
            fail(f"{KIT / name} is missing: install SmartMed first")
    say("OK", "SmartMed is installed")
    if not (SSI / "SsiProofAuthenticator.java").exists():
        fail(f"SsiProofAuthenticator.java is missing: copy it into {SSI}")
    say("OK", "the source of the Keycloak component is here")
    STATE.mkdir(parents=True, exist_ok=True)
    run(["docker", "version", "--format", "Docker {{.Server.Version}}"])
    say("OK", "Docker is running")
    disk = shutil.disk_usage("/").free / 1024**3
    say("OK" if disk >= 5 else "WARN", f"free disk space: {disk:.1f} GB (5 or more is better)")
    memory = re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())
    ram = int(memory.group(1)) / 1024**2
    say("OK" if ram >= 2 else "WARN", f"available RAM: {ram:.1f} GB (2 or more is better)")


# ---------- Step 1 ----------
def download_code():
    title("STEP 1 - Download the SSI code")
    clone("https://github.com/SaraAbouAziz/ssi-blockchain-core.git", CORE, "smartmed_SSI_v4")
    ignore = ROOT / ".gitignore"
    lines = ignore.read_text().splitlines() if ignore.exists() else []
    for name in ("ssi-blockchain-core", "von-network", "stato", "logs", "build"):
        if f"ssi/{name}/" not in lines:
            lines.append(f"ssi/{name}/")
    ignore.write_text("\n".join(lines) + "\n")
    say("OK", ".gitignore protects downloaded code, saved data and logs")


# ---------- Step 2 ----------
def ledger_ready():
    status, answer = http("GET", LEDGER + "/status", show=False)
    return status == 200 and answer["ready"]


def von_images():
    command = ["docker", "image", "inspect", "von-network-base", "von-network-webserver"]
    return subprocess.run(command, capture_output=True).returncode == 0


def von_env():
    command = ["docker", "network", "inspect", "bridge",
               "-f", "{{(index .IPAM.Config 0).Gateway}}"]
    address = subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()
    return {**os.environ, "DOCKERHOST": address}


def start_ledger():
    title("STEP 2 - Start the VON Network (Indy ledger)")
    if ledger_ready():
        say("SKIP", "the ledger is already running")
        return
    clone("https://github.com/bcgov/von-network.git", VON)
    if von_images():
        say("SKIP", "the VON images are already built")
    else:
        say("INFO", "building the VON images: this can take several minutes")
        run(["./manage", "build"], VON, von_env())
        if not von_images():
            fail("the VON images were not created: read the lines above")
    run(["./manage", "start"], VON, von_env())
    wait_for("the 4 ledger nodes are getting ready", ledger_ready, 120)
    say("OK", f"the ledger is ready: {LEDGER}")


# ---------- Step 3 ----------
def agents_ready():
    for agent in (ISSUER, HOLDER, VERIFIER):
        status, answer = http("GET", agent + "/status/ready", show=False)
        if status != 200 or not answer["ready"]:
            return False
    return True


def start_agents():
    title("STEP 3 - Start the three agents (Issuer, Holder, Verifier)")
    compose = SSI / "docker-compose.yaml"
    if compose.exists():
        say("SKIP", "docker-compose.yaml is already corrected")
    else:
        text = (CORE / "smartmed_SSI_v3" / "docker-compose.yaml").read_text()
        text = text.replace("acapy-agent:py3.12-nightly", "acapy-agent:1.6.3")
        text = text.replace("http://localhost:8020", "http://acapy-issuer:8020")
        text = text.replace("http://localhost:8030", "http://acapy-holder:8030")
        text = text.replace("http://localhost:8040", "http://acapy-verifier:8040")
        text = text.replace('"80', '"127.0.0.1:80')
        compose.write_text(text)
        say("OK", "docker-compose.yaml copied from v3 and corrected")
    run(["docker", "compose", "up", "-d", "--no-recreate"], SSI)
    wait_for("the agents are getting ready", agents_ready, 90)
    say("OK", "Issuer, Holder and Verifier are ready")


# ---------- Step 4 ----------
def prepare_issuer():
    title("STEP 4 - The Ministry publishes its identity and the medical license")
    public = api("GET", ISSUER + "/wallet/did/public")["result"]
    saved = load("creddef.json")
    if public and saved:
        cred_def_id = saved["credential_definition_id"]
        status, answer = http("GET", f"{ISSUER}/credential-definitions/{cred_def_id}")
        if cred_def_id.startswith(public["did"]) and status == 200 and answer["credential_definition"]:
            say("SKIP", f"already published by DID {public['did']}")
            return cred_def_id
    did = api("POST", ISSUER + "/wallet/did/create",
              {"method": "sov", "options": {"key_type": "ed25519"}})
    save("did.json", did)
    name = did["result"]["did"]
    say("OK", f"DID created: {name}")
    api("POST", LEDGER + "/register",
        {"did": name, "verkey": did["result"]["verkey"],
         "alias": "MinistryOfHealth", "role": "ENDORSER"})
    say("OK", "DID registered on the ledger as ENDORSER")
    api("POST", f"{ISSUER}/wallet/did/public?did={name}")
    say("OK", "DID is now the public identity of the Ministry")
    schema = api("POST", ISSUER + "/schemas",
                 {"schema_name": "Healthcare_Professional_License",
                  "schema_version": "3.0", "attributes": list(DOCTOR)})
    save("schema.json", schema)
    say("OK", f"schema published: {schema['schema_id']}")
    cred_def = api("POST", ISSUER + "/credential-definitions",
                   {"schema_id": schema["schema_id"], "support_revocation": False,
                    "tag": "official_medical_license_v3"})
    save("creddef.json", cred_def)
    say("OK", f"credential definition published: {cred_def['credential_definition_id']}")
    return cred_def["credential_definition_id"]


# ---------- Steps 5 and 6 ----------
def active_connection(agent, invitation_id):
    url = f"{agent}/connections?state=active&invitation_msg_id={invitation_id}"
    found = http("GET", url, show=False)[1]["results"]
    return found[0]["connection_id"] if found else None


def connect(agent, name, file):
    saved = load(file)
    if saved:
        connection = active_connection(agent, saved["invi_msg_id"])
        if connection:
            say("SKIP", f"{name} and Holder are already connected")
            return connection
    invitation = api("POST", agent + "/out-of-band/create-invitation",
                     {"handshake_protocols": ["https://didcomm.org/didexchange/1.0"],
                      "use_public_did": False})
    save(file, invitation)
    say("OK", f"{name} created an invitation")
    api("POST", HOLDER + "/out-of-band/receive-invitation", invitation["invitation"])
    say("OK", "Holder accepted the invitation")
    connection = wait_for("the secure connection is opening",
                          lambda: active_connection(agent, invitation["invi_msg_id"]), 30)
    say("OK", f"{name} and Holder are connected")
    return connection


def has_license(cred_def_id, email):
    query = urllib.parse.quote(json.dumps({"cred_def_id": cred_def_id, "attr::email::value": email}))
    return http("GET", f"{HOLDER}/credentials?wql={query}", show=False)[1]["results"]


def issue_license(connection, cred_def_id, person):
    who = f"{person['first_name']} {person['last_name']} <{person['email']}>"
    if has_license(cred_def_id, person["email"]):
        say("SKIP", f"the Holder already has the license of {who}")
        return
    values = [{"name": key, "value": value} for key, value in person.items()]
    api("POST", ISSUER + "/issue-credential-2.0/send",
        {"connection_id": connection, "auto_remove": False,
         "filter": {"indy": {"cred_def_id": cred_def_id}},
         "credential_preview": {
             "@type": "https://didcomm.org/issue-credential/2.0/credential-preview",
             "attributes": values}})
    wait_for("the license is travelling to the Holder",
             lambda: has_license(cred_def_id, person["email"]), 30)
    say("OK", f"license issued to {who}")


# ---------- Step 7 ----------
def ask_proof(connection, cred_def_id, email):
    say("INFO", f"the Verifier asks for a proof of the license of {email}")
    request = api("POST", VERIFIER + "/present-proof-2.0/send-request",
                  {"connection_id": connection, "auto_verify": True, "auto_remove": False,
                   "presentation_request": {"indy": {
                       "name": "EHR_Access_Validation", "version": "1.0",
                       "requested_attributes": {"medico": {
                           "names": ["email", "role", "specialization",
                                     "clearance_level", "license_number"],
                           "restrictions": [{"cred_def_id": cred_def_id,
                                             "attr::email::value": email}]}},
                       "requested_predicates": {}}}})
    number = request["pres_ex_id"]
    seen = []

    def finished():
        record = http("GET", f"{VERIFIER}/present-proof-2.0/records/{number}", show=False)[1]
        if record["state"] not in seen:
            seen.append(record["state"])
            say("LOG", f"verifier | proof {number[:8]}: {record['state']}")
        return record if record["state"] in ("done", "abandoned") else None

    record = wait_for("the Holder is answering", finished, 30)
    valid = record.get("verified") == "true"
    if valid:
        groups = record["by_format"]["pres"]["indy"]["requested_proof"]["revealed_attr_groups"]
        for name, value in groups["medico"]["values"].items():
            say("LOG", f"verifier | {name} = {value['raw']}")
        say("OK", "the Verifier says: the proof is valid")
    else:
        say("INFO", "the Verifier says: there is no valid proof")
    return number, valid


# ---------- Step 8 ----------
def running_pid(name):
    pid = (load("pids.json") or {}).get(name)
    command = Path(f"/proc/{pid}/cmdline")
    if command.exists() and SERVICES[name] in command.read_text():
        return pid
    return None


def start_service(name, port, command, folder, env):
    if port_open(port):
        say("SKIP", f"{name} is already running on port {port}")
        if running_pid(name) is None:
            say("INFO", f"you started {name} by hand: its logs are only in its terminal")
        return
    say("RUN", f"{name}: " + " ".join(str(part) for part in command))
    with open(LOGS / f"{name}.log", "w") as log:
        process = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    pids = load("pids.json") or {}
    pids[name] = process.pid
    save("pids.json", pids)


def stop_service(name):
    pid = running_pid(name)
    if pid is None:
        return False
    os.killpg(pid, signal.SIGTERM)
    wait_for(f"{name} is closing", lambda: running_pid(name) is None, 60)
    return True


def build_component(env):
    source = SSI / "SsiProofAuthenticator.java"
    jar = KIT / "keycloak-21.1.2/providers/ssi-proof.jar"
    if jar.exists() and jar.stat().st_mtime > source.stat().st_mtime:
        say("SKIP", "the Keycloak component is already compiled")
        return False
    build = SSI / "build"
    services = build / "META-INF/services"
    services.mkdir(parents=True, exist_ok=True)
    (services / "org.keycloak.authentication.AuthenticatorFactory").write_text(
        "ssi.SsiProofAuthenticator\n")
    java = Path(env["JAVA_HOME"]) / "bin"
    libraries = KIT / "keycloak-21.1.2/lib/lib"
    run([java / "javac", "-cp", f"{libraries}/main/*:{libraries}/boot/*", "-d", build, source])
    run([java / "jar", "--create", "--file", jar, "-C", build, "."])
    say("OK", "the Keycloak component is compiled and installed")
    return True


def component_loaded(env):
    url = ADMIN + "/authentication/authenticator-providers"
    return "ssi-proof" in [item["id"] for item in api("GET", url, token=admin_token(env))]


def start_smartmed():
    title("STEP 8 - Start SmartMed (Fabric, bridge, Keycloak, Django)")
    env = {**read_env(KIT / "smartmed.env"), "PYTHONUNBUFFERED": "1"}
    run(["docker", "start", *FABRIC])
    start_service("bridge", 9090, ["python3", KIT / "ponte_fabric.py"], KIT, env)
    doctor, guest = {"email": DOCTOR["email"]}, {"email": GUEST["email"]}
    wait_for("the smart contract is waking up",
             lambda: http("POST", BRIDGE, form=doctor) == (200, True), 90)
    if http("POST", BRIDGE, form=guest) != (200, False):
        fail("the smart contract should say no to the guest")
    say("OK", "the smart contract says yes to the doctor and no to the guest")
    rebuilt = build_component(env)
    if port_open(8080) and (rebuilt or not component_loaded(env)):
        say("INFO", "Keycloak must restart to load the component")
        if not stop_service("keycloak"):
            fail("you started Keycloak by hand: press Ctrl+C in its terminal and run this again")
    start_service("keycloak", 8080,
                  [KIT / "keycloak-21.1.2/bin/kc.sh", "start-dev", "--http-relative-path=/auth",
                   "--http-host=127.0.0.1"], KIT, env)
    wait_for("Keycloak is starting", lambda: http("GET", REALM, show=False)[0] == 200, 180)
    say("OK", "Keycloak answers")
    django = KIT / "smartmed-mvp/django_app"
    start_service("django", 8000, [django / ".venv/bin/python", "manage.py", "runserver"], django, env)
    wait_for("Django is starting", lambda: http("GET", API, show=False)[0] == 401, 60)
    say("OK", "Django answers, and refuses who has no token (401)")


# ---------- Step 9 ----------
def admin_token(env):
    return api("POST", KEYCLOAK + "/realms/master/protocol/openid-connect/token",
               form={"grant_type": "password", "client_id": "admin-cli",
                     "username": env["KEYCLOAK_ADMIN"],
                     "password": env["KEYCLOAK_ADMIN_PASSWORD"]})["access_token"]


def remove_roles(admin, app):
    manager = api("GET", ADMIN + "/clients?clientId=realm-management", token=admin)[0]["id"]
    user = api("GET", f"{ADMIN}/clients/{app}/service-account-user", token=admin)["id"]
    url = f"{ADMIN}/users/{user}/role-mappings/clients/{manager}"
    roles = [role for role in api("GET", url, token=admin)
             if role["name"] in ("impersonation", "view-users")]
    if roles:
        api("DELETE", url, roles, token=admin)
        say("OK", "removed the dangerous roles: " + ", ".join(role["name"] for role in roles))
    else:
        say("SKIP", "smartmed-app has no dangerous roles")


def configure_keycloak(cred_def_id):
    title("STEP 9 - Keycloak will check the SSI proof by itself")
    admin = admin_token(read_env(KIT / "smartmed.env"))
    client = api("GET", ADMIN + "/clients?clientId=smartmed-app", token=admin)[0]
    remove_roles(admin, client["id"])
    flows = ADMIN + "/authentication/flows"
    steps = flows + "/ssi-login/executions"
    if "ssi-login" not in [flow["alias"] for flow in api("GET", flows, token=admin)]:
        api("POST", flows, {"alias": "ssi-login", "providerId": "basic-flow",
                            "topLevel": True, "builtIn": False}, token=admin)
        api("POST", steps + "/execution", {"provider": "ssi-proof"}, token=admin)
        say("OK", "new login flow created: ssi-login")
    step = api("GET", steps, token=admin)[0]
    step["requirement"] = "REQUIRED"
    api("PUT", steps, step, token=admin)
    settings = {"alias": "ssi-settings", "config": {
        "verifier_url": VERIFIER, "cred_def_id": cred_def_id, "max_age_seconds": str(MAX_AGE), "revocation_url": REVOCATION}}
    saved = step.get("authenticationConfig")
    if saved:
        api("PUT", f"{ADMIN}/authentication/config/{saved}", {"id": saved, **settings}, token=admin)
    else:
        api("POST", f"{ADMIN}/authentication/executions/{step['id']}/config", settings, token=admin)
    say("OK", f"accepted license: {cred_def_id}")
    say("OK", f"a proof expires after {MAX_AGE} seconds and works only once")
    flow = [item for item in api("GET", flows, token=admin) if item["alias"] == "ssi-login"][0]
    client["authenticationFlowBindingOverrides"] = {"direct_grant": flow["id"]}
    api("PUT", f"{ADMIN}/clients/{client['id']}", client, token=admin)
    say("OK", "direct login on smartmed-app: no more password, only an SSI proof")


# ---------- Steps 10 and 11 ----------
def ask_token(client, form):
    status, answer = http("POST", TOKENS, form={**client, **form})
    if status == 200:
        return answer["access_token"]
    say("INFO", f"Keycloak refuses: {answer.get('error_description') or answer['error']}")
    return None


def token_for(number, client):
    say("INFO", f"15. the gateway sends to Keycloak only the proof number {number[:8]}...")
    return ask_token(client, {"grant_type": "password", "scope": "openid email",
                              "pres_ex_id": number})


def enter_smartmed(connection, cred_def_id, email, client):
    number, _ = ask_proof(connection, cred_def_id, email)
    before = log_sizes()
    token = token_for(number, client)
    if token is None:
        show_logs(before)
        return number, "no token"
    say("OK", "Keycloak gave a token, without a password")
    say("INFO", "16. the gateway sends the token to the Holder on the encrypted channel")
    api("POST", f"{VERIFIER}/connections/{connection}/send-message", {"content": token})
    say("INFO", "the doctor's app calls SmartMed with the token")
    status, answer = http("GET", API, token=token)
    show_logs(before)
    say("INFO", f"SmartMed answers: HTTP {status} {answer}")
    return number, str(status)


# ---------- Step 12 ----------
def try_token(client, form):
    before = log_sizes()
    token = ask_token(client, form)
    show_logs(before)
    return "no token" if token is None else "GOT A TOKEN"


def false_license(connection):
    saved = load("creddef_false.json")
    if saved is None or not saved["credential_definition_id"].startswith(load("did.json")["result"]["did"]):
        saved = api("POST", ISSUER + "/credential-definitions",
                    {"schema_id": load("schema.json")["schema_id"], "support_revocation": False,
                     "tag": "false_license"})
        save("creddef_false.json", saved)
    issue_license(connection, saved["credential_definition_id"], DOCTOR)
    return saved["credential_definition_id"]


def attack(client, issuer_connection, verifier_connection, used_proof, old_proof, old_time):
    title("STEP 12 - Attacks by somebody who stole the secret of smartmed-app")
    proof = {"grant_type": "password", "scope": "openid email"}
    results = []

    write("\n  Attack 1: use only the secret")
    service = ask_token(client, {"grant_type": "client_credentials"})
    before = log_sizes()
    status, _ = http("GET", API, token=service)
    show_logs(before)
    results.append(("only the secret", "403", str(status)))

    write("\n  Attack 2: ask for the token of the doctor (it worked before)")
    result = try_token(client, {"grant_type": EXCHANGE, "subject_token": service,
                                "requested_subject": "medico"})
    results.append(("token of another user", "no token", result))

    write("\n  Attack 3: read the list of the users (it worked before)")
    status, _ = http("GET", ADMIN + "/users", token=service)
    results.append(("list of the users", "403", str(status)))

    write("\n  Attack 4: use the name and the password of the doctor (it worked before)")
    result = try_token(client, {**proof, "username": "medico", "password": "prova"})
    results.append(("password of the doctor", "no token", result))

    write("\n  Attack 5: invent the number of a proof")
    result = try_token(client, {**proof, "pres_ex_id": str(uuid.uuid4())})
    results.append(("invented proof", "no token", result))

    write("\n  Attack 6: use again the proof that the doctor already used")
    result = try_token(client, {**proof, "pres_ex_id": used_proof})
    results.append(("proof used twice", "no token", result))

    write("\n  Attack 7: a license of the doctor signed with another key")
    say("INFO", "we suppose that the Verifier is deceived: only Keycloak can stop it")
    number, _ = ask_proof(verifier_connection, false_license(issuer_connection), DOCTOR["email"])
    result = try_token(client, {**proof, "pres_ex_id": number})
    results.append(("false license", "no token", result))

    write("\n  Attack 8: use an old proof, never used (the one of step 7)")
    missing = MAX_AGE + 2 - (time.monotonic() - old_time)
    if missing > 0:
        say("WAIT", f"{missing:.0f} seconds, so that the proof becomes old")
        time.sleep(missing)
    result = try_token(client, {**proof, "pres_ex_id": old_proof})
    results.append(("old proof", "no token", result))
    return results


def report(results):
    title("FINAL REPORT")
    write(f"  {'TEST':<27}{'EXPECTED':<12}{'RESULT':<14}OUTCOME")
    for name, expected, result in results:
        write(f"  {name:<27}{expected:<12}{result:<14}{'PASS' if expected == result else 'FAILED'}")
    passed = sum(expected == result for _, expected, result in results)
    write(f"\n  {passed} tests passed out of {len(results)}")
    write(f"  Full log of this run: {RUN_LOG}")
    if passed < len(results):
        sys.exit(1)
    write("  To switch everything off: python3 automazione_ssi.py stop")


# ---------- Stop ----------
def stop_all():
    title("STOP - Switch everything off (no data is deleted)")
    for name in SERVICES:
        if stop_service(name):
            say("OK", f"{name} stopped")
        else:
            say("SKIP", f"{name} is not running, or you started it by hand (use Ctrl+C there)")
    run(["docker", "stop", *FABRIC])
    run(["docker", "compose", "stop"], SSI)
    run(["./manage", "stop"], VON, von_env())
    say("OK", "everything is off: run the script again to restart")


# ---------- Main ----------
def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["stop"]:
        stop_all()
        return
    if sys.argv[1:]:
        fail("usage: python3 automazione_ssi.py [stop]")
    check_machine()
    download_code()
    start_ledger()
    start_agents()
    cred_def_id = prepare_issuer()

    title("STEP 5 - The doctor receives the license")
    issuer_connection = connect(ISSUER, "Issuer", "invito_issuer.json")
    issue_license(issuer_connection, cred_def_id, DOCTOR)

    title("STEP 6 - The doctor connects to the SmartMed gateway")
    verifier_connection = connect(VERIFIER, "Verifier", "invito_verifier.json")

    title("STEP 7 - The SSI works alone: request and check a proof")
    old_proof, valid = ask_proof(verifier_connection, cred_def_id, DOCTOR["email"])
    old_time = time.monotonic()
    if not valid:
        fail("the doctor's proof is not valid")

    secrets = read_env(KIT / "client.env")
    client = {"client_id": secrets["CLIENT_ID"], "client_secret": secrets["CLIENT_SECRET"]}
    start_smartmed()
    configure_keycloak(cred_def_id)

    title("STEP 10 - The doctor enters SmartMed with the SSI")
    used_proof, doctor = enter_smartmed(verifier_connection, cred_def_id, DOCTOR["email"], client)

    title("STEP 11 - Negative tests")
    write("\n  Test A: somebody without a license")
    _, nobody = enter_smartmed(verifier_connection, cred_def_id, NOBODY, client)
    write("\n  Test B: a guest with a real license, but from another domain")
    issue_license(issuer_connection, cred_def_id, GUEST)
    _, guest = enter_smartmed(verifier_connection, cred_def_id, GUEST["email"], client)

    attacks = attack(client, issuer_connection, verifier_connection, used_proof, old_proof, old_time)
    report([(DOCTOR["email"], "200", doctor),
            (NOBODY, "no token", nobody),
            (GUEST["email"], "403", guest), *attacks])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        fail("stopped by you (Ctrl+C): run the script again to continue")
