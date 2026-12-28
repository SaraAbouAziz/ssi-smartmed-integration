#!/usr/bin/env python3
"""Runs the tests for the paper. It uses the functions of automazione_ssi.py.

python3 test_paper.py          all the tests
python3 test_paper.py T2 T4    only some of them

T1 faults   T2 latency   T3 load   T4 traceability   T5 revocation   T6 security
"""
import base64
import csv
import json
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path

import automazione_ssi as base

# ---------- What to measure ----------
LOGINS = 50                # T2: how many times each thing is measured
WARM_UP = 5                # T2: first logins, not counted
DOCTORS = (1, 2, 5, 10)    # T3: how many doctors enter at the same time
APPS = (1, 2, 5, 10, 20)   # T3: how many apps use a token at the same time
REQUESTS = 40              # T3: requests for each number of people
DECISIONS = 10             # T4: accesses to look for on the blockchain
REVOCATIONS = 10           # T5: how many times a revocation is measured
REGISTRY = 1000            # licenses in one revocation registry

# ---------- Names ----------
RESULTS = base.SSI / "results"
REVOCATION_URL = "http://localhost:6543"
ORDER = ["T6", "T5", "T4", "T2", "T3", "T1"]
NODES = ["von-node1-1", "von-node2-1", "von-node3-1", "von-node4-1"]
ALICE, BOB = base.DOCTOR["email"], base.GUEST["email"]
CARLA = {
    "first_name": "Carla", "last_name": "Verdi",
    "license_number": "MED-ITA-2026-889901",
    "issuing_authority": "National Health Ministry", "issue_date": "2026-03-20",
    "role": "Physician", "specialization": "Neurology",
    "clearance_level": "Level-2-Medium", "email": "carla@midiacom.uff.br",
}
SETUP = {}


# ---------- Small tools ----------
def quiet(method, url, **data):
    return base.http(method, url, show=False, **data)


def timed(work, *arguments):
    start = time.perf_counter()
    result = work(*arguments)
    return result, (time.perf_counter() - start) * 1000


def output(*command, env=None):
    done = subprocess.run(command, capture_output=True, text=True, env=env)
    if done.returncode != 0:
        base.fail(f"{' '.join(map(str, command))}: {done.stderr.strip()[-300:]}")
    return done.stdout.strip()


def admin(method, path, body=None):
    env = base.read_env(base.KIT / "smartmed.env")
    login = {"grant_type": "password", "client_id": "admin-cli",
             "username": env["KEYCLOAK_ADMIN"], "password": env["KEYCLOAK_ADMIN_PASSWORD"]}
    url = base.KEYCLOAK + "/realms/master/protocol/openid-connect/token"
    token = quiet("POST", url, form=login)[1]["access_token"]
    status, answer = quiet(method, base.ADMIN + path, body=body, token=token)
    if status not in (200, 201, 204):
        base.fail(f"Keycloak {method} {path} answered {status}: {answer}")
    return answer


def fabric_samples():
    env = base.read_env(base.KIT / "smartmed.env")
    return Path(env.get("FABRIC_SAMPLES", base.ROOT / "fabric-samples"))


def change_app(**changes):
    client = admin("GET", "/clients?clientId=smartmed-app")[0]
    client["attributes"].update(changes.pop("attributes", {}))
    client.update(changes)
    admin("PUT", f"/clients/{client['id']}", client)


# ---------- Results ----------
def check(checks, name, expected, result):
    checks.append([name, expected, str(result)])
    tag = "PASS" if expected == str(result) else "WARN"
    base.say(tag, f"{name}: {result} (expected: {expected})")


def note(notes, text):
    notes.append(text)
    base.say("NOTE", text)


def save_csv(name, header, rows):
    with open(RESULTS / name, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def summary(values):
    ordered = sorted(values)
    deviation = statistics.stdev(values)
    margin = 1.96 * deviation / math.sqrt(len(values))
    p95 = ordered[math.ceil(0.95 * len(ordered)) - 1]
    return [len(values), *(round(number) for number in (
        statistics.fmean(values), deviation, margin, statistics.median(values), p95))]


STATS = ["n", "mean (ms)", "sd", "95% CI (+/-)", "median", "p95"]


def write_report():
    lines = ["# Results of the tests", ""]
    for name in ["environment", *sorted(ORDER)]:
        file = RESULTS / f"{name}.json"
        if not file.exists():
            continue
        data = json.loads(file.read_text())
        lines += [f"## {data['title']}", "", f"Date: {data['date']}", ""]
        tables = list(data["tables"])
        if data["checks"]:
            rows = [[*row, "PASS" if row[1] == row[2] else "FAILED"] for row in data["checks"]]
            tables.insert(0, ["Checks", ["test", "expected", "result", "outcome"], rows])
        for title, header, rows in tables:
            lines += [f"**{title}**", "", "| " + " | ".join(header) + " |",
                      "|" + "---|" * len(header)]
            lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
            lines.append("")
        lines += [f"- {text}" for text in data["notes"]] + [""]
    (RESULTS / "summary.md").write_text("\n".join(lines))


def save_result(name, title, checks=(), tables=(), notes=()):
    data = {"title": title, "date": time.strftime("%Y-%m-%d %H:%M"),
            "checks": list(checks), "tables": list(tables), "notes": list(notes)}
    (RESULTS / f"{name}.json").write_text(json.dumps(data, indent=2))
    write_report()


# ---------- One access, step by step ----------
def prove(email, license_id, checked=True, old=None, poll=0.01, gate=None):
    medico = {"names": ["email", "role", "specialization", "clearance_level", "license_number"],
              "restrictions": [{"cred_def_id": license_id, "attr::email::value": email}]}
    question = {"name": "EHR_Access_Validation", "version": "1.0",
                "requested_attributes": {"medico": medico}, "requested_predicates": {}}
    if checked:
        question["non_revoked"] = {"to": int(time.time())}
    if old is not None:
        medico["non_revoked"] = {"to": old}
    start = time.perf_counter()
    status, record = quiet("POST", base.VERIFIER + "/present-proof-2.0/send-request", body={
        "connection_id": gate or SETUP["verifier"], "auto_verify": True, "auto_remove": False,
        "presentation_request": {"indy": question}})
    times = {"request": (time.perf_counter() - start) * 1000}
    start = time.perf_counter()
    while status == 200 and record["state"] not in ("done", "abandoned"):
        if time.perf_counter() - start > 30:
            break
        time.sleep(poll)
        status, record = quiet("GET", f"{base.VERIFIER}/present-proof-2.0/records/{record['pres_ex_id']}")
    times["proof"] = (time.perf_counter() - start) * 1000
    return record if status == 200 else {"pres_ex_id": "none", "state": "no answer"}, times


def ask_keycloak(number):
    status, answer = quiet("POST", base.TOKENS, form={
        **SETUP["client"], "grant_type": "password", "scope": "openid email", "pres_ex_id": number})
    return answer if status == 200 else {}


def got_token(number):
    return "GOT A TOKEN" if ask_keycloak(number) else "no token"


def open_smartmed(token):
    return str(quiet("GET", base.API, token=token)[0])


def login(email, poll=0.01, gate=None):
    record, times = prove(email, SETUP["license"], poll=poll, gate=gate)
    answer, times["token"] = timed(ask_keycloak, record["pres_ex_id"])
    if not answer:
        return "no token", times, answer
    url = f"{base.VERIFIER}/connections/{gate or SETUP['verifier']}/send-message"
    _, times["message"] = timed(lambda: quiet("POST", url, body={"content": answer["access_token"]}))
    status, times["smartmed"] = timed(open_smartmed, answer["access_token"])
    times["total"] = sum(times.values())
    return status, times, answer


def until_it_works():
    start = time.monotonic()
    while login(ALICE)[0] != "200":
        if time.monotonic() - start > 300:
            base.fail("5 minutes passed, and the doctor cannot enter yet")
        time.sleep(0.5)


def ask_proof(connection, license_id, email):
    base.say("INFO", f"the Verifier asks: license of {email}, and not revoked")
    record, times = prove(email, license_id)
    valid = record.get("verified") == "true"
    base.say("INFO", f"the Verifier says: {'valid' if valid else 'not valid'} ({times['proof']:.0f} ms)")
    return record["pres_ex_id"], valid


base.ask_proof = ask_proof


# ---------- Licenses and users ----------
def licenses(email, holder=base.HOLDER):
    query = urllib.parse.quote(json.dumps(
        {"cred_def_id": SETUP["license"], "attr::email::value": email}))
    return quiet("GET", f"{holder}/credentials?wql={query}")[1]["results"]


def issue(person, connection=None, holder=base.HOLDER):
    values = [{"name": key, "value": value} for key, value in person.items()]
    status, answer = quiet("POST", base.ISSUER + "/issue-credential-2.0/send", body={
        "connection_id": connection or SETUP["issuer"], "auto_remove": False,
        "filter": {"indy": {"cred_def_id": SETUP["license"]}},
        "credential_preview": {
            "@type": "https://didcomm.org/issue-credential/2.0/credential-preview",
            "attributes": values}})
    if status != 200:
        base.fail(f"the Issuer answered {status}: {answer}")
    end = time.monotonic() + 60
    while not licenses(person["email"], holder):
        if time.monotonic() > end:
            base.fail("the license did not arrive to the Holder")
        time.sleep(0.05)
    return answer["cred_ex_id"]


def revoke(number):
    status, answer = quiet("POST", base.ISSUER + "/revocation/revoke",
                           body={"cred_ex_id": number, "publish": True})
    if status != 200:
        base.fail(f"the revocation did not work: {status} {answer}")


def throw_away(email):
    for item in licenses(email):
        quiet("DELETE", f"{base.HOLDER}/credential/{item['referent']}")


def find_users(email):
    return admin("GET", f"/users?email={email}&exact=true")


def create_user(name, email):
    if not find_users(email):
        admin("POST", "/users", {"username": name, "email": email, "firstName": name,
                                 "lastName": "Test", "emailVerified": True, "enabled": True})
    return find_users(email)[0]


# ---------- Preparation ----------
def enable_revocation():
    base.title("STEP A - The Issuer can revoke a license")
    show = ["docker", "inspect", "acapy-issuer", "-f", "{{range .Mounts}}{{.Name}} {{end}}"]
    if "issuer-wallet" in output(*show):
        base.say("SKIP", "the Issuer is already prepared")
        return
    before = quiet("GET", base.ISSUER + "/wallet/did/public")[1]["result"]
    backup = base.STATE / "issuer_wallet.tar"
    base.run(["docker", "compose", "stop", "issuer"], base.SSI)
    with open(backup, "wb") as file:
        subprocess.run(["docker", "cp", "acapy-issuer:/home/aries/.acapy_agent", "-"],
                       stdout=file, check=True)
    base.say("OK", f"wallet of the Issuer copied in {backup}")
    with open(backup, "rb") as file:
        subprocess.run(["docker", "compose", "run", "--rm", "-T", "--no-deps", "--user", "root",
                        "--entrypoint", "tar", "issuer", "-xf", "-", "-C", "/home/aries"],
                       cwd=base.SSI, stdin=file, check=True)
    base.run(["docker", "compose", "up", "-d", "issuer", "revocation"], base.SSI)
    base.wait_for("the Issuer is starting again", base.agents_ready, 90)
    after = quiet("GET", base.ISSUER + "/wallet/did/public")[1]["result"]
    if before != after:
        base.fail(f"the Issuer changed identity: before {before}, now {after}")
    base.say("OK", "same wallet and same identity, now on a volume that is not lost")


def revocable_license():
    base.title("STEP B - The new license, that can be revoked")
    schema = base.load("schema.json")["schema_id"]
    saved = base.load("creddef_revocable.json")
    if saved and saved["credential_definition_id"].startswith(schema.split(":")[0]):
        base.say("SKIP", "already published")
    else:
        saved = base.api("POST", base.ISSUER + "/credential-definitions",
                         {"schema_id": schema, "support_revocation": True,
                          "revocation_registry_size": REGISTRY, "wait_for_revocation_setup": False,
                          "tag": "official_medical_license_v4"})
        base.save("creddef_revocable.json", saved)
    number = saved["credential_definition_id"]
    url = f"{base.ISSUER}/revocation/active-registry/{number}"
    base.wait_for("the revocation registry is getting ready", lambda: quiet("GET", url)[0] == 200, 180)
    base.say("OK", f"accepted license: {number}")
    return number


def prepare():
    base.LOGS.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    for name in ("revocation_server.py", "docker-compose.override.yaml"):
        if not (base.SSI / name).exists():
            base.fail(f"{name} is missing: copy it into {base.SSI}")
    base.check_machine()
    base.download_code()
    base.start_ledger()
    base.start_agents()
    enable_revocation()
    SETUP["old_license"] = base.prepare_issuer()
    SETUP["license"] = revocable_license()
    base.title("STEPS 5 and 6 - Connections and licenses")
    SETUP["issuer"] = base.connect(base.ISSUER, "Issuer", "invito_issuer.json")
    SETUP["verifier"] = base.connect(base.VERIFIER, "Verifier", "invito_verifier.json")
    base.issue_license(SETUP["issuer"], SETUP["old_license"], base.DOCTOR)
    for person in (base.DOCTOR, base.GUEST):
        base.issue_license(SETUP["issuer"], SETUP["license"], person)
    secrets = base.read_env(base.KIT / "client.env")
    SETUP["client"] = {"client_id": secrets["CLIENT_ID"], "client_secret": secrets["CLIENT_SECRET"]}
    base.start_smartmed()
    base.REVOCATION = REVOCATION_URL
    base.configure_keycloak(SETUP["license"])
    result, _, answer = login(ALICE)
    if result != "200":
        base.fail(f"the doctor should enter, but the result is: {result}")
    base.say("OK", "everything is ready: the doctor enters with the new license")
    SETUP["first_token"], SETUP["first_time"] = answer["access_token"], time.monotonic()


def environment():
    samples = fabric_samples()
    batch = (samples / "test-network/configtx/configtx.yaml").read_text()
    model = re.search(r"model name.*: (.*)", Path("/proc/cpuinfo").read_text()).group(1)
    memory = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1))
    peer = output(samples / "bin/peer", "version")
    rows = [
        ["CPU", f"{model}, {os.cpu_count()} cores"],
        ["RAM", f"{memory / 1024**2:.1f} GB"],
        ["Linux kernel", output("uname", "-r")],
        ["Docker", output("docker", "version", "--format", "{{.Server.Version}}")],
        ["ACA-Py", quiet("GET", base.VERIFIER + "/status")[1]["version"]],
        ["VON Network", "commit " + output("git", "-C", base.VON, "rev-parse", "--short", "HEAD")],
        ["SmartMed", "commit " + output("git", "-C", base.KIT / "smartmed-mvp", "rev-parse", "--short", "HEAD")],
        ["Fabric", re.search(r"Version: (\S+)", peer).group(1)],
        ["Fabric BatchTimeout", re.search(r"BatchTimeout: (\S+)", batch).group(1)],
        ["Fabric MaxMessageCount", re.search(r"MaxMessageCount: (\S+)", batch).group(1)],
        ["Keycloak", "21.1.2"],
        ["Access token lifetime", f"{admin('GET', '')['accessTokenLifespan']} s"],
    ]
    save_result("environment", "Test environment", tables=[["Machine and versions", ["item", "value"], rows]])


# ---------- T6: security ----------
def browser_login():
    back = "http://localhost:8000/"
    browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
    query = urllib.parse.urlencode({"client_id": "smartmed-app", "response_type": "code",
                                    "scope": "openid email", "redirect_uri": back})
    try:
        page = browser.open(f"{base.REALM}/protocol/openid-connect/auth?{query}").read().decode()
        form = unescape(re.search(r'action="([^"]+)"', page).group(1))
        data = urllib.parse.urlencode({"username": "medico", "password": "prova"}).encode()
        last_page = browser.open(form, data).geturl()
    except urllib.error.HTTPError as error:
        last_page = error.geturl()
    code = urllib.parse.parse_qs(urllib.parse.urlsplit(last_page).query).get("code")
    if code is None:
        return "no token"
    status, answer = quiet("POST", base.TOKENS, form={
        **SETUP["client"], "grant_type": "authorization_code", "code": code[0], "redirect_uri": back})
    return open_smartmed(answer["access_token"]) if status == 200 else "no token"


def refresh(answer):
    if "refresh_token" not in answer:
        return "no token"
    status, _ = quiet("POST", base.TOKENS, form={
        **SETUP["client"], "grant_type": "refresh_token", "refresh_token": answer["refresh_token"]})
    return "GOT A TOKEN" if status == 200 else "no token"


def changed_token(token):
    head, body, signature = token.split(".")
    data = json.loads(base64.urlsafe_b64decode(body + "=="))
    data["email"] = ALICE
    body = base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    return f"{head}.{body}.{signature}"


def test_security():
    checks, notes = [], []
    file = RESULTS / "T6.json"
    if file.exists():
        notes = [text for text in json.loads(file.read_text())["notes"] if text.startswith("before")]
    base.write("\n  The 11 tests of automazione_ssi.py, with the new license")
    old_proof, _ = ask_proof(None, SETUP["license"], ALICE)
    old_time = time.monotonic()
    used_proof, alice = base.enter_smartmed(SETUP["verifier"], SETUP["license"], ALICE, SETUP["client"])
    _, nobody = base.enter_smartmed(SETUP["verifier"], SETUP["license"], base.NOBODY, SETUP["client"])
    _, bob = base.enter_smartmed(SETUP["verifier"], SETUP["license"], BOB, SETUP["client"])
    attacks = base.attack(SETUP["client"], SETUP["issuer"], SETUP["verifier"],
                          used_proof, old_proof, old_time)
    base.title("T6 - Security")
    for row in [(ALICE, "200", alice), (base.NOBODY, "no token", nobody), (BOB, "403", bob), *attacks]:
        check(checks, *row)

    base.write("\n  Attack 9: the password of the doctor, on the login page of the browser")
    if admin("GET", "/clients?clientId=smartmed-app")[0]["standardFlowEnabled"]:
        note(notes, f"before closing the browser login, the stolen password gave: {browser_login()}")
        change_app(standardFlowEnabled=False)
        base.say("OK", "browser login of smartmed-app closed")
    check(checks, "password in the browser", "no token", browser_login())

    base.write("\n  Attack 10: the password of the doctor, with another client of Keycloak")
    _, answer = quiet("POST", base.TOKENS, form={
        "client_id": "admin-cli", "grant_type": "password", "scope": "openid email",
        "username": "medico", "password": "prova"})
    check(checks, "password with another client", "403", open_smartmed(answer["access_token"]))

    base.write("\n  Attack 11: a new token without a new proof (refresh token)")
    if "refresh_token" in login(ALICE)[2]:
        note(notes, f"before closing the refresh tokens, a second token without a proof: {refresh(login(ALICE)[2])}")
        change_app(attributes={"use.refresh.tokens": "false"})
        base.say("OK", "refresh tokens of smartmed-app closed")
    check(checks, "token without a new proof", "no token", refresh(login(ALICE)[2]))

    base.write("\n  Attack 12: the guest writes the email of the doctor in his token")
    token = login(BOB)[2]["access_token"]
    check(checks, "changed token", "401", open_smartmed(changed_token(token)))

    base.write("\n  Attack 13: 20 requests at the same time with one proof, 5 times")
    given = []
    for _ in range(5):
        number = prove(ALICE, SETUP["license"])[0]["pres_ex_id"]
        with ThreadPoolExecutor(20) as pool:
            answers = list(pool.map(ask_keycloak, [number] * 20))
        given.append(sum(answer != {} for answer in answers))
    check(checks, "tokens given by one proof", "1 1 1 1 1", " ".join(map(str, given)))

    base.write("\n  Attack 14: reach the services from outside the VM")
    address = output("hostname", "-I").split()[0]
    visible = [name for port, name in base.PORTS.items() if port != 9000
               and quiet("GET", f"http://{address}:{port}/")[0] != 0]
    check(checks, "services visible from outside", "none", " ".join(visible) or "none")
    return checks, [], notes


# ---------- T5: revocation ----------
def test_revocation():
    checks, notes, rows = [], [], []
    email = CARLA["email"]
    throw_away(email)
    for user in find_users(email):
        admin("DELETE", f"/users/{user['id']}")

    number = issue(CARLA)
    check(checks, "license without a Keycloak user", "no token", login(email)[0])
    user = create_user("carla", email)
    check(checks, "license and Keycloak user", "200", login(email)[0])
    admin("PUT", f"/users/{user['id']}", {**user, "enabled": False})
    check(checks, "disabled Keycloak user", "no token", login(email)[0])
    admin("PUT", f"/users/{user['id']}", user)

    token = login(email)[2]["access_token"]
    proof = prove(email, SETUP["license"])[0]["pres_ex_id"]
    before = int(time.time())
    time.sleep(2)
    revoke(number)
    check(checks, "revoked license", "no token", login(email)[0])
    check(checks, "proof made before the revocation", "no token", got_token(proof))
    record, _ = prove(email, SETUP["license"], checked=False)
    note(notes, f"revocation not asked: the Verifier says verified = {record.get('verified')}")
    check(checks, "revocation not asked", "no token", got_token(record["pres_ex_id"]))
    record, _ = prove(email, SETUP["license"], old=before)
    note(notes, f"old list of the revocations: the Verifier says verified = {record.get('verified')}")
    check(checks, "old list of the revocations", "no token", got_token(record["pres_ex_id"]))
    note(notes, f"token given before the revocation, used after it: {open_smartmed(token)}")

    throw_away(email)
    number = issue(CARLA)
    check(checks, "new license after the revocation", "200", login(email)[0])
    for turn in range(REVOCATIONS):
        _, revoking = timed(revoke, number)
        result, refusing = timed(login, email)
        throw_away(email)
        number, issuing = timed(issue, CARLA)
        rows.append([turn + 1, round(issuing), round(revoking), round(refusing), result[0]])
        base.say("INFO", f"{turn + 1}/{REVOCATIONS} revoked in {revoking:.0f} ms, then: {result[0]}")
    save_csv("revocation.csv", ["turn", "issue_ms", "revoke_ms", "refused_login_ms", "result"], rows)
    refused = sum(row[4] == "no token" for row in rows)
    check(checks, "refused right after a revocation", f"{REVOCATIONS} of {REVOCATIONS}",
          f"{refused} of {REVOCATIONS}")
    table = [["issue a license", *summary([row[1] for row in rows])],
             ["revoke and publish on the ledger", *summary([row[2] for row in rows])],
             ["login refused after the revocation", *summary([row[3] for row in rows])]]
    return checks, [["Times of the revocation", ["step", *STATS], table]], notes


# ---------- T4: traceability ----------
def peer(organization, *arguments):
    samples = fabric_samples()
    domain = f"org{organization}.example.com"
    folder = samples / "test-network/organizations/peerOrganizations" / domain
    env = {"FABRIC_CFG_PATH": str(samples / "config"), "CORE_PEER_TLS_ENABLED": "true",
           "CORE_PEER_LOCALMSPID": f"Org{organization}MSP",
           "CORE_PEER_ADDRESS": "localhost:7051" if organization == 1 else "localhost:9051",
           "CORE_PEER_TLS_ROOTCERT_FILE": str(folder / f"peers/peer0.{domain}/tls/ca.crt"),
           "CORE_PEER_MSPCONFIGPATH": str(folder / f"users/User1@{domain}/msp")}
    return output(samples / "bin/peer", *arguments, env=env)


def chain(organization):
    return json.loads(re.search(r"\{.*\}", peer(organization, "channel", "getinfo", "-c", "mychannel")).group())


def text64(value):
    return base64.b64decode(value).decode()


def read_block(number):
    samples = fabric_samples()
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "block.pb"
        peer(1, "channel", "fetch", str(number), file, "-c", "mychannel")
        block = json.loads(output(samples / "bin/configtxlator", "proto_decode",
                                  "--type", "common.Block", "--input", file))
    valid = base64.b64decode(block["metadata"]["metadata"][2])
    rows = []
    for place, item in enumerate(block["data"]["data"]):
        header = item["payload"]["header"]["channel_header"]
        action = item["payload"]["data"]["actions"][0]["payload"]
        question = action["chaincode_proposal_payload"]["input"]["chaincode_spec"]["input"]["args"]
        answer = action["action"]["proposal_response_payload"]["extension"]
        rows.append([number, header["timestamp"], header["tx_id"][:16], text64(question[1]),
                     text64(answer["response"]["payload"]), answer["events"]["event_name"],
                     len(action["action"]["endorsements"]), "VALID" if valid[place] == 0 else "INVALID"])
    return rows


def ledger_transactions():
    rows, page = [], 1
    while True:
        status, answer = quiet("GET", f"{base.LEDGER}/ledger/domain?page={page}&page_size=100")
        if status != 200 or not answer["results"]:
            return rows
        rows += answer["results"]
        page += 1


def test_traceability():
    checks, notes = [], []
    tokens = {ALICE: login(ALICE)[2]["access_token"], BOB: login(BOB)[2]["access_token"]}
    before = chain(1)["height"]
    asked = [ALICE, BOB] * (DECISIONS // 2)
    answers = [open_smartmed(tokens[email]) for email in asked]
    time.sleep(1)
    after = chain(1)
    rows = [row for number in range(before, after["height"]) for row in read_block(number)]
    save_csv("blocks.csv", ["block", "time", "transaction", "email", "decision", "event",
                            "signatures", "state"], rows)
    check(checks, "transactions written", str(DECISIONS), len(rows))
    expected = [[email, "true" if status == "200" else "false"] for email, status in zip(asked, answers)]
    same = expected == [row[3:5] for row in rows]
    check(checks, "blockchain and SmartMed say the same", "yes", "yes" if same else "no")
    good = all(row[6:] == [2, "VALID"] for row in rows)
    check(checks, "all valid and signed by two organizations", "yes", "yes" if good else "no")
    check(checks, "Org1 and Org2 have the same chain", "yes", "yes" if chain(2) == after else "no")

    transactions = ledger_transactions()
    ledger = json.dumps(transactions)
    private = [value for person in (base.DOCTOR, base.GUEST, CARLA)
               for key, value in person.items() if key in ("last_name", "license_number", "email")]
    found = sum(value in ledger for value in private)
    check(checks, "personal data on the Indy ledger", "0", found)
    note(notes, f"transactions read on the Indy ledger: {len(transactions)}")
    clear = sum("@" in row[3] for row in rows)
    note(notes, f"Fabric transactions with the email in clear: {clear} of {len(rows)}")
    note(notes, f"blocks {before}-{after['height'] - 1} of mychannel are in blocks.csv")
    table = [[row[0], row[3], row[4], row[5], row[6], row[7]] for row in rows]
    header = ["block", "email", "decision", "event", "signatures", "state"]
    return checks, [["What the blockchain remembers", header, table]], notes


# ---------- T2: latency ----------
def password_token():
    return quiet("POST", base.TOKENS, form={
        "client_id": "admin-cli", "grant_type": "password", "scope": "openid email",
        "username": "medico", "password": "prova"})[0]


def test_latency():
    checks, raw = [], []
    for _ in range(WARM_UP):
        login(ALICE)
    results = []
    for turn in range(LOGINS):
        result, times, _ = login(ALICE)
        results.append(result)
        raw += [["login", step, turn + 1, value] for step, value in times.items()]
        if (turn + 1) % 10 == 0:
            base.say("INFO", f"{turn + 1}/{LOGINS} logins done")
    check(checks, "logins that ended well", str(LOGINS), results.count("200"))

    def measure(name, work):
        base.say("INFO", f"measuring: {name}")
        for turn in range(LOGINS):
            raw.append(["alone", name, turn + 1, timed(work)[1]])

    measure("proof, license that cannot be revoked", lambda: prove(ALICE, SETUP["old_license"], checked=False))
    measure("proof, license checked for revocation", lambda: prove(ALICE, SETUP["license"]))
    measure("token with a password (before the SSI)", password_token)
    question = json.dumps({"function": "EvaluateRequest", "Args": [ALICE]})
    measure("smart contract, only read (query)",
            lambda: peer(1, "chaincode", "query", "-C", "mychannel", "-n", "smartmed", "-c", question))
    measure("smart contract, written in a block (bridge)",
            lambda: quiet("POST", base.BRIDGE, form={"email": ALICE}))
    save_csv("latency.csv", ["group", "step", "turn", "ms"], raw)

    def table(group):
        steps = list(dict.fromkeys(row[1] for row in raw if row[0] == group))
        return [[step, *summary([row[3] for row in raw if row[:2] == [group, step]])] for step in steps]

    ssi = table("login")
    total = ssi[-1][2]
    notes = []
    note(notes, f"the SSI part (all but SmartMed) is {100 * (total - ssi[-2][2]) / total:.0f}% of a login")
    return checks, [["One complete login", ["step", *STATS], ssi],
                    ["Single parts", ["part", *STATS], table("alone")]], notes


# ---------- T3: load ----------
def meet(agent, holder):
    invitation = quiet("POST", agent + "/out-of-band/create-invitation", body={
        "handshake_protocols": ["https://didcomm.org/didexchange/1.0"], "use_public_did": False})[1]
    quiet("POST", holder + "/out-of-band/receive-invitation", body=invitation["invitation"])
    end = time.monotonic() + 60
    while not base.active_connection(agent, invitation["invi_msg_id"]):
        if time.monotonic() > end:
            base.fail(f"{holder} cannot connect to {agent}")
        time.sleep(0.1)
    return base.active_connection(agent, invitation["invi_msg_id"])


def start_holders(names):
    network = output("docker", "inspect", "acapy-verifier", "-f",
                     "{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{end}}")
    for number, name in enumerate(names, 1):
        output("docker", "run", "-d", "--rm", "--name", name, "--network", network,
               "--add-host", "host.docker.internal:host-gateway", "-p", f"127.0.0.1:{8100 + number}:8031",
               "ghcr.io/openwallet-foundation/acapy-agent:1.6.3", "start", "--label", name,
               "--inbound-transport", "http", "0.0.0.0", "8030", "--outbound-transport", "http",
               "--admin", "0.0.0.0", "8031", "--admin-insecure-mode", "--endpoint", f"http://{name}:8030",
               "--genesis-url", "http://host.docker.internal:9000/genesis", "--wallet-type", "askar",
               "--wallet-name", name, "--wallet-key", name, "--auto-provision", "--auto-accept-invites",
               "--auto-accept-requests", "--auto-store-credential", "--auto-respond-credential-offer",
               "--auto-respond-presentation-request", "--log-level", "error")


def prepare_doctor(number, name):
    holder = f"http://localhost:{8100 + number}"
    base.wait_for(f"{name} is starting", lambda: quiet("GET", holder + "/status/ready")[0] == 200, 120)
    email = f"{name}@midiacom.uff.br"
    person = {**base.DOCTOR, "license_number": f"MED-TEST-{number:03}", "email": email}
    issue(person, meet(base.ISSUER, holder), holder)
    create_user(name, email)
    return email, meet(base.VERIFIER, holder)


def processor():
    numbers = [int(value) for value in Path("/proc/stat").read_text().split("\n")[0].split()[1:]]
    return sum(numbers), numbers[3] + numbers[4]


def crowd(people, work):
    turns = REQUESTS // people

    def person(number):
        return [timed(work, number) for _ in range(turns)]

    total, idle = processor()
    start = time.perf_counter()
    with ThreadPoolExecutor(people) as pool:
        answers = [answer for one in pool.map(person, range(people)) for answer in one]
    seconds = time.perf_counter() - start
    total, idle = processor()[0] - total, processor()[1] - idle
    good = sum(result[0] == "200" for result, _ in answers)
    numbers = summary([value for _, value in answers])
    return answers, [people, len(answers), len(answers) - good, f"{good / seconds:.2f}",
                     numbers[1], numbers[4], numbers[5], f"{100 * (1 - idle / total):.0f}%"]


def average(answers, step):
    values = [result[1][step] for result, _ in answers if step in result[1]]
    return round(statistics.fmean(values)) if values else "-"


def test_load():
    checks, raw, logins, decisions = [], [], [], []
    names = [f"doctor{number}" for number in range(1, max(DOCTORS) + 1)]
    base.say("INFO", f"{len(names)} doctors, each one with his Holder and his license")
    start_holders(names)
    try:
        doctors = [prepare_doctor(number, name) for number, name in enumerate(names, 1)]
        for people in DOCTORS:
            answers, row = crowd(people, lambda number: login(doctors[number][0], 0.1, doctors[number][1])[:2])
            logins.append(row + [average(answers, step) for step in ("proof", "token", "smartmed")])
            raw += [["login", people, result[0], value] for result, value in answers]
            base.say("INFO", f"{people} doctors: {row[3]} logins/s, {row[2]} errors, CPU {row[7]}")
            until_it_works()
    finally:
        output("docker", "stop", "-t", "2", *names)
    for people in APPS:
        token = login(ALICE)[2]["access_token"]
        answers, row = crowd(people, lambda number: (open_smartmed(token), {}))
        decisions.append(row)
        raw += [["decision", people, result[0], value] for result, value in answers]
        base.say("INFO", f"{people} apps: {row[3]} decisions/s, {row[2]} errors, CPU {row[7]}")
        until_it_works()
    save_csv("load.csv", ["test", "people", "result", "ms"], raw)
    check(checks, "errors in the logins", "0", sum(row[2] for row in logins))
    check(checks, "errors in the decisions", "0", sum(row[2] for row in decisions))
    header = ["at the same time", "requests", "errors", "per second", "mean (ms)", "median", "p95", "CPU"]
    return checks, [["Complete logins, each doctor with his Holder",
                     [*header, "proof (ms)", "token (ms)", "SmartMed (ms)"], logins],
                    ["Only the decision, with a token already given", header, decisions]], []


# ---------- T1: faults ----------
def switch(action, names):
    output("docker", action, *names)


def stop_program(name):
    if not base.stop_service(name):
        base.fail(f"you started {name} by hand: close it with Ctrl+C, then run this again")


def docker_fault(name, containers, login_result, access_result):
    return [name, lambda: switch("stop", containers), lambda: switch("start", containers),
            login_result, access_result]


def test_faults():
    checks, rows = [], []
    check(checks, "no token", "401", quiet("GET", base.API)[0])
    lifetime = admin("GET", "")["accessTokenLifespan"]
    missing = lifetime + 5 - (time.monotonic() - SETUP["first_time"])
    if missing > 0:
        base.say("WAIT", f"{missing:.0f} seconds, so that the first token expires")
        time.sleep(missing)
    check(checks, f"token older than {lifetime} seconds", "401", open_smartmed(SETUP["first_token"]))

    faults = [
        docker_fault("one Indy node of 4", NODES[3:], "200", "200"),
        docker_fault("all the Indy nodes", NODES, "denied", "200"),
        docker_fault("revocation service", ["ssi-revocation"], "denied", "200"),
        docker_fault("Verifier agent", ["acapy-verifier"], "denied", "200"),
        docker_fault("Fabric peer of Org2", base.FABRIC[2:], "denied", "denied"),
        docker_fault("Fabric orderer", base.FABRIC[:1], "denied", "denied"),
        ["bridge", lambda: stop_program("bridge"), base.start_smartmed, "denied", "denied"],
        ["Keycloak", lambda: stop_program("keycloak"), base.start_smartmed, "denied", "denied"],
    ]
    for name, stop, start, login_result, access_result in faults:
        base.write(f"\n  Switched off: {name}")
        token = login(ALICE)[2]["access_token"]
        stop()
        access, access_time = timed(open_smartmed, token)
        (entered, _, _), login_time = timed(login, ALICE)
        check(checks, f"{name} off, new login", login_result, "200" if entered == "200" else "denied")
        check(checks, f"{name} off, token already given", access_result, "200" if access == "200" else "denied")
        begin = time.monotonic()
        start()
        until_it_works()
        back = time.monotonic() - begin
        base.say("OK", f"the doctor enters again {back:.0f} seconds after the restart")
        rows.append([name, entered, f"{login_time / 1000:.1f}", access, f"{access_time / 1000:.1f}", f"{back:.0f}"])
    header = ["switched off", "new login", "answer after (s)", "token already given", "answer after (s)",
              "works again after (s)"]
    return checks, [["One part switched off at a time", header, rows]], []


# ---------- Main ----------
TESTS = {
    "T1": ("T1 - Faults", test_faults), "T2": ("T2 - Latency", test_latency),
    "T3": ("T3 - Load", test_load), "T4": ("T4 - Traceability", test_traceability),
    "T5": ("T5 - Revocation", test_revocation), "T6": ("T6 - Security", test_security),
}


def main():
    wanted = sys.argv[1:] or ORDER
    if not set(wanted) <= set(ORDER):
        sys.exit("usage: python3 test_paper.py [T1] [T2] [T3] [T4] [T5] [T6]")
    start = time.monotonic()
    prepare()
    environment()
    results = []
    for name in ORDER:
        if name in wanted:
            title, test = TESTS[name]
            base.title(title)
            checks, tables, notes = test()
            save_result(name, title, checks, tables, notes)
            results += checks
    base.title("FINAL REPORT")
    for name, expected, result in results:
        outcome = "PASS" if expected == result else "FAILED"
        base.write(f"  {name:<48}{expected:<12}{result:<14}{outcome}")
    passed = sum(expected == result for _, expected, result in results)
    base.write(f"\n  {passed} checks passed out of {len(results)}, in {(time.monotonic() - start) / 60:.0f} minutes")
    base.write(f"  Tables and numbers: {RESULTS / 'summary.md'}")
    base.write(f"  Full log of this run: {base.RUN_LOG}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        base.fail("stopped by you (Ctrl+C): run the script again, also with only the missing tests")
