#!/usr/bin/env python3
"""Runs the whole SSI v3 + SmartMed test (steps 0-11 of guida_SSI_SmartMed.md).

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
API = "http://localhost:8000/api/v1/logs/"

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


# ---------- Messages ----------
def title(text):
    print(f"\n{'=' * 70}\n{text}\n{'=' * 70}", flush=True)


def say(tag, text):
    print(f"  {'[' + tag + ']':<7}{text}", flush=True)


def fail(text):
    say("FAIL", text)
    sys.exit(1)


# ---------- Tools ----------
def save(name, data):
    (STATE / name).write_text(json.dumps(data, indent=2))


def load(name):
    file = STATE / name
    return json.loads(file.read_text()) if file.exists() else None


def run(command, folder=None, env=None):
    say("RUN", " ".join(str(part) for part in command))
    log = LOGS / "last_command.log"
    with open(log, "w") as output:
        result = subprocess.run(command, cwd=folder, env=env,
                                stdout=output, stderr=subprocess.STDOUT)
    text = log.read_text()
    if result.returncode != 0:
        print("\n".join(text.splitlines()[-15:]))
        fail(f"the command stopped with error code {result.returncode}")
    return text


def http(method, url, body=None, form=None, token=None):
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
    if status not in (200, 201, 204):
        fail(f"{method} {url} answered {status}: {answer}")
    return answer


def wait_for(what, check, seconds):
    say("WAIT", f"{what} (max {seconds} seconds)")
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        time.sleep(1)
    fail(f"time is over: {what}. Read the files in {LOGS}")


def port_open(port):
    with socket.socket() as test:
        test.settimeout(1)
        return test.connect_ex(("127.0.0.1", port)) == 0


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
    for name in ("smartmed.env", "client.env", "ponte_fabric.py", "prova.sh"):
        if not (KIT / name).exists():
            fail(f"{KIT / name} is missing: install SmartMed first")
    say("OK", "SmartMed is installed")
    LOGS.mkdir(parents=True, exist_ok=True)
    STATE.mkdir(parents=True, exist_ok=True)
    run(["docker", "info"])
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
    for name in ("ssi-blockchain-core", "von-network", "stato", "logs"):
        if f"ssi/{name}/" not in lines:
            lines.append(f"ssi/{name}/")
    ignore.write_text("\n".join(lines) + "\n")
    say("OK", ".gitignore protects downloaded code, saved data and logs")


# ---------- Step 2 ----------
def ledger_ready():
    status, answer = http("GET", LEDGER + "/status")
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
            fail(f"the VON images were not created: read {LOGS / 'last_command.log'}")
    run(["./manage", "start"], VON, von_env())
    wait_for("the 4 ledger nodes are getting ready", ledger_ready, 120)
    say("OK", f"the ledger is ready: {LEDGER}")


# ---------- Step 3 ----------
def agents_ready():
    for agent in (ISSUER, HOLDER, VERIFIER):
        status, answer = http("GET", agent + "/status/ready")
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
    found = api("GET", url)["results"]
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
    return api("GET", f"{HOLDER}/credentials?wql={query}")["results"]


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
    url = f"{VERIFIER}/present-proof-2.0/records/{request['pres_ex_id']}"

    def finished():
        record = api("GET", url)
        return record if record["state"] in ("done", "abandoned") else None

    record = wait_for("the Holder is answering", finished, 30)
    if record["state"] != "done" or record.get("verified") != "true":
        say("INFO", f"no valid proof (state: {record['state']})")
        return None
    groups = record["by_format"]["pres"]["indy"]["requested_proof"]["revealed_attr_groups"]
    values = {key: value["raw"] for key, value in groups["medico"]["values"].items()}
    say("OK", f"proof verified: {values['role']}, {values['email']}")
    return values


# ---------- Step 8 ----------
def start_service(name, port, command, folder, env):
    if port_open(port):
        say("SKIP", f"{name} is already running on port {port}")
        return
    say("RUN", f"{name}: " + " ".join(str(part) for part in command))
    with open(LOGS / f"{name}.log", "w") as log:
        process = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    pids = load("pids.json") or {}
    pids[name] = process.pid
    save("pids.json", pids)


def start_smartmed(client):
    title("STEP 8 - Start SmartMed (Fabric, bridge, Keycloak, Django)")
    env = {**read_env(KIT / "smartmed.env"), "PYTHONUNBUFFERED": "1"}
    run(["docker", "start", *FABRIC])
    start_service("bridge", 9090, ["python3", KIT / "ponte_fabric.py"], KIT, env)
    doctor = {"email": DOCTOR["email"]}
    wait_for("the smart contract is waking up",
             lambda: http("POST", BRIDGE, form=doctor) == (200, True), 90)
    say("OK", "Fabric and the bridge answer")
    start_service("keycloak", 8080,
                  [KIT / "keycloak-21.1.2/bin/kc.sh", "start-dev", "--http-relative-path=/auth",
                   "--http-host=127.0.0.1", "--features=token-exchange"], KIT, env)
    wait_for("Keycloak is starting", lambda: http("GET", REALM)[0] == 200, 180)
    status, _ = http("POST", REALM + "/protocol/openid-connect/token",
                     form={**client, "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange"})
    if status == 501:
        fail("Keycloak runs without token-exchange: "
             "stop it (Ctrl+C in its terminal) and run this script again")
    say("OK", "Keycloak answers and token-exchange is active")
    django = KIT / "smartmed-mvp/django_app"
    start_service("django", 8000, [django / ".venv/bin/python", "manage.py", "runserver"], django, env)
    wait_for("Django is starting", lambda: http("GET", API)[0] == 401, 60)
    say("OK", "Django answers")
    output = run([KIT / "prova.sh"], KIT, env)
    codes = re.findall(r"HTTP (\d+)", output)
    if codes != ["200", "403", "401"]:
        fail(f"SmartMed alone should answer 200, 403, 401 but answered {codes}")
    say("OK", "SmartMed alone works: doctor 200, guest 403, no token 401")


# ---------- Step 9 ----------
def give_roles():
    title("STEP 9 - Allow smartmed-app to ask for a token on behalf of a user")
    env = read_env(KIT / "smartmed.env")
    admin = api("POST", KEYCLOAK + "/realms/master/protocol/openid-connect/token",
                form={"grant_type": "password", "client_id": "admin-cli",
                      "username": env["KEYCLOAK_ADMIN"],
                      "password": env["KEYCLOAK_ADMIN_PASSWORD"]})["access_token"]
    app = api("GET", ADMIN + "/clients?clientId=smartmed-app", token=admin)[0]["id"]
    manager = api("GET", ADMIN + "/clients?clientId=realm-management", token=admin)[0]["id"]
    user = api("GET", f"{ADMIN}/clients/{app}/service-account-user", token=admin)["id"]
    url = f"{ADMIN}/users/{user}/role-mappings/clients/{manager}"
    present = [role["name"] for role in api("GET", url, token=admin)]
    missing = [name for name in ("impersonation", "view-users") if name not in present]
    if not missing:
        say("SKIP", "the roles impersonation and view-users are already there")
        return
    roles = [api("GET", f"{ADMIN}/clients/{manager}/roles/{name}", token=admin) for name in missing]
    api("POST", url, roles, token=admin)
    say("OK", "roles added: " + ", ".join(missing))


# ---------- Steps 10 and 11 ----------
def token_for(email, client):
    url = REALM + "/protocol/openid-connect/token"
    service = api("POST", url, form={**client, "grant_type": "client_credentials"})["access_token"]
    say("OK", "15a. SmartMed got its own token")
    query = urllib.parse.urlencode({"email": email, "exact": "true"})
    users = api("GET", f"{ADMIN}/users?{query}", token=service)
    if not users:
        say("INFO", f"no Keycloak user has the email {email}")
        return None
    name = users[0]["username"]
    answer = api("POST", url, form={
        **client, "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "subject_token": service, "requested_subject": name})
    say("OK", f"15b. token received on behalf of '{name}', without a password")
    return answer["access_token"]


def enter_smartmed(connection, cred_def_id, email, client):
    proof = ask_proof(connection, cred_def_id, email)
    if proof is None:
        say("INFO", "without a valid proof Keycloak is never contacted")
        return "no token"
    token = token_for(proof["email"], client)
    if token is None:
        return "no token"
    api("POST", f"{VERIFIER}/connections/{connection}/send-message", {"content": token})
    say("OK", "16.  token sent to the Holder on the encrypted channel")
    status, answer = http("GET", API, token=token)
    say("INFO", f"SmartMed answers: HTTP {status} {answer}")
    return str(status)


def report(results):
    title("FINAL REPORT")
    print(f"  {'WHO':<27}{'EXPECTED':<12}{'RESULT':<12}TEST")
    for email, expected, result in results:
        print(f"  {email:<27}{expected:<12}{result:<12}{'PASS' if expected == result else 'FAILED'}")
    if all(expected == result for _, expected, result in results):
        print("\n  ALL TESTS PASSED: the SSI is integrated in SmartMed.")
        print("  To switch everything off: python3 automazione_ssi.py stop")
    else:
        print("\n  SOME TESTS FAILED: read the messages above and the files in ssi/logs/")
        sys.exit(1)


# ---------- Stop ----------
def stop_all():
    title("STOP - Switch everything off (no data is deleted)")
    LOGS.mkdir(parents=True, exist_ok=True)
    for name, pid in (load("pids.json") or {}).items():
        process = Path(f"/proc/{pid}/cmdline")
        if process.exists() and SERVICES[name] in process.read_text():
            os.killpg(pid, signal.SIGTERM)
            say("OK", f"{name} stopped")
        else:
            say("SKIP", f"{name} is not running, or you started it by hand (use Ctrl+C there)")
    run(["docker", "stop", *FABRIC])
    run(["docker", "compose", "stop"], SSI)
    run(["./manage", "stop"], VON, von_env())
    say("OK", "everything is off: run the script again to restart")


# ---------- Main ----------
def main():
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
    if ask_proof(verifier_connection, cred_def_id, DOCTOR["email"]) is None:
        fail("the doctor's proof is not valid")

    secrets = read_env(KIT / "client.env")
    client = {"client_id": secrets["CLIENT_ID"], "client_secret": secrets["CLIENT_SECRET"]}
    start_smartmed(client)
    give_roles()

    title("STEP 10 - The doctor enters SmartMed with the SSI")
    doctor = enter_smartmed(verifier_connection, cred_def_id, DOCTOR["email"], client)

    title("STEP 11 - Negative tests")
    print("  Test A: somebody without a license")
    nobody = enter_smartmed(verifier_connection, cred_def_id, NOBODY, client)
    print("  Test B: a guest with a real license, but from another domain")
    issue_license(issuer_connection, cred_def_id, GUEST)
    guest = enter_smartmed(verifier_connection, cred_def_id, GUEST["email"], client)

    report([(DOCTOR["email"], "200", doctor),
            (NOBODY, "no token", nobody),
            (GUEST["email"], "403", guest)])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        fail("stopped by you (Ctrl+C): run the script again to continue")
