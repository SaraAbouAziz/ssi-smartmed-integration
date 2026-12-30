#!/usr/bin/env python3
"""The next tests for the paper. It uses the functions of test_paper.py and automazione_ssi.py.

python3 test_paper2.py           everything that is still missing
python3 test_paper2.py round     only the next round of T1-T6
python3 test_paper2.py T7 T9     only some of the new tests, again

T7 shorter waits of Fabric    T8 read, send or write?    T9 random arrivals
T10 far machines              T11 a code instead of the email
"""
import copy
import csv
import fcntl
import hashlib
import hmac
import json
import math
import os
import queue
import random
import re
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import automazione_ssi as base
import test_paper as tp

# ---------- What to measure ----------
ROUNDS = 3                              # how many times T1-T6 are repeated
DOCTORS = (1, 2, 5, 10, 20)             # T3: how many doctors enter at the same time
APPS = (1, 2, 5, 10, 20)                # T3: how many apps use a token at the same time
WARM_UP, SECONDS = 10, 60               # T3: seconds not counted, then seconds counted
WAITS = ("2s", "1s", "500ms", "250ms")  # T7: how long Fabric waits before closing a block
WAIT_RUNS = 20                          # T7: logins and decisions for each wait
IN_A_ROW = 1000                         # T8: requests one after the other, like the colleagues
WRITTEN = 30                            # T8: the same when each one waits for its block
RATES = (0.5, 1, 2, 5, 10, 20)          # T9: decisions that arrive in one second
LOGIN_RATES = (0.5, 1, 2, 4)            # T9: logins that arrive in one second
ARRIVAL_SECONDS = 60                    # T9: how long people keep arriving
DELAYS = (50, 100, 200)                 # T10: milliseconds of a round trip on the network
FAR_LOGINS = 15                         # T10: logins for each distance
CODES = 10                              # T11: accesses to look for on the blockchain

# ---------- Names ----------
PAPER = base.SSI / "results_paper"
GATEWAY = base.SSI / "ponte_gateway"
CODE_KEY = base.STATE / "code_key"
NORMAL_WAIT = WAITS[0]
MODES = {"read": "only read", "send": "sent, no wait for the block", "write": "written in a block"}
FAR = {
    "the doctor": {"acapy-holder": 8031},
    "the Indy ledger": {name: 9702 + 2 * place for place, name in enumerate(tp.NODES)},
    "the second organization": {"peer0.org2.example.com": 9051},
}
PARTS = {"doctor": "wallets of the doctors", "acapy-holder": "wallets of the doctors",
         "acapy-verifier": "Verifier", "ssi-revocation": "Verifier", "von-": "Indy ledger",
         "orderer": "Fabric", "peer0": "Fabric", "dev-peer0": "Fabric"}
PROGRAMS = {"keycloak": "Keycloak", "django": "SmartMed", "bridge": "SmartMed"}
STUDENT = {1: 12.71, 2: 4.303, 4: 2.776, 9: 2.262, 14: 2.145, 19: 2.093, 29: 2.045, 49: 2.010, 99: 1.984}

base.SERVICES["bridge"] = "ponte_"


# ---------- Statistics ----------
def margin(values):
    known = max(size for size in STUDENT if size <= len(values) - 1)
    return STUDENT[known] * statistics.stdev(values) / math.sqrt(len(values))


def summary(values):
    ordered = sorted(values)
    p95 = ordered[math.ceil(0.95 * len(ordered)) - 1]
    numbers = [statistics.fmean(values), statistics.stdev(values), margin(values), statistics.median(values), p95]
    return [len(values), *(round(number, 1) if number < 20 else round(number) for number in numbers)]


tp.summary = summary


# ---------- Who uses the processor ----------
def work_done():
    seconds = dict.fromkeys([*PARTS.values(), *PROGRAMS.values()], 0)
    names = tp.output("docker", "ps", "--format", "{{.Names}}").split()
    urls = [f"http://docker/containers/{name}/stats?stream=false&one-shot=true" for name in names]
    answers = tp.output("curl", "-s", "--unix-socket", "/var/run/docker.sock", *urls)
    for name, answer in zip(names, answers.splitlines()):
        for start, part in PARTS.items():
            if name.startswith(start):
                seconds[part] += json.loads(answer)["cpu_stats"]["cpu_usage"]["total_usage"] / 1e9
                break
    leaders = {str(base.running_pid(name)): part for name, part in PROGRAMS.items()}
    for file in Path("/proc").glob("[0-9]*/stat"):
        try:
            fields = file.read_text().rsplit(")", 1)[1].split()
        except OSError:
            continue
        if fields[3] in leaders:
            seconds[leaders[fields[3]]] += sum(map(int, fields[11:15])) / os.sysconf("SC_CLK_TCK")
    return seconds


def full_queues():
    names, values = [line.split()[1:] for line in Path("/proc/net/netstat").read_text().splitlines()[:2]]
    return int(dict(zip(names, values))["ListenOverflows"])


# ---------- T3, longer: everybody works for the same time ----------
@contextmanager
def many_doctors(number):
    names = [f"doctor{place}" for place in range(1, number + 1)]
    base.say("INFO", f"{number} doctors, each one with his Holder and his license")
    tp.start_holders(names)
    try:
        yield [tp.prepare_doctor(place, name) for place, name in enumerate(names, 1)]
    finally:
        tp.output("docker", "stop", "-t", "2", *names)


def crowd(people, work):
    begin = time.perf_counter() + WARM_UP
    end = begin + SECONDS

    def person(number):
        done = []
        while time.perf_counter() < end:
            result, milliseconds = tp.timed(work, number)
            done.append((time.perf_counter(), result, milliseconds))
        return done

    with ThreadPoolExecutor(people) as pool:
        groups = [pool.submit(person, number) for number in range(people)]
        time.sleep(WARM_UP)
        clock, before, parts, queues = time.perf_counter(), tp.processor(), work_done(), full_queues()
        time.sleep(max(0, end - time.perf_counter()))
        clock, after, parts_after = time.perf_counter() - clock, tp.processor(), work_done()
        answers = [answer for group in groups for answer in group.result()]
    answers = [(result, milliseconds) for moment, result, milliseconds in answers if begin <= moment < end]
    good = sum(result[0] == "200" for result, _ in answers)
    numbers = summary([milliseconds for _, milliseconds in answers])
    busy = 100 * (1 - (after[1] - before[1]) / (after[0] - before[0]))
    share = {part: 100 * (parts_after[part] - parts[part]) / clock / os.cpu_count() for part in parts}
    row = [people, len(answers), len(answers) - good, f"{good / SECONDS:.2f}",
           numbers[1], numbers[4], numbers[5], f"{busy:.0f}%"]
    return answers, row, share, full_queues() - queues


def test_load():
    checks, notes, raw, logins, decisions, processor = [], [], [], [], [], []
    with many_doctors(max(DOCTORS)) as doctors:
        for people in DOCTORS:
            answers, row, share, _ = crowd(
                people, lambda number: tp.login(doctors[number][0], 0.1, doctors[number][1])[:2])
            logins.append(row + [tp.average(answers, step) for step in ("proof", "token", "smartmed")])
            processor.append([people, *(round(value) for value in share.values())])
            raw += [["login", people, result[0], round(value, 1)] for result, value in answers]
            base.say("INFO", f"{people} doctors: {row[1]} logins, {row[3]} per second, {row[2]} errors, CPU {row[7]}")
            tp.until_it_works()
    for people in APPS:
        token = tp.login(tp.ALICE)[2]["access_token"]
        answers, row, _, queues = crowd(people, lambda number: (tp.open_smartmed(token), {}))
        decisions.append(row)
        raw += [["decision", people, result[0], round(value, 1)] for result, value in answers]
        base.say("INFO", f"{people} apps: {row[1]} decisions, {row[3]} per second, {row[2]} errors, CPU {row[7]}")
        if queues:
            tp.note(notes, f"{people} apps: {queues} connections found a full queue and had to try again")
        tp.until_it_works()
    tp.save_csv("load.csv", ["test", "people", "result", "ms"], raw)
    tp.check(checks, "errors in the logins", "0", sum(row[2] for row in logins))
    tp.check(checks, "errors in the decisions", "0", sum(row[2] for row in decisions))
    header = ["at the same time", "requests", "errors", "per second", "mean (ms)", "median", "p95", "CPU"]
    return checks, [["Complete logins, each doctor with his Holder",
                     [*header, "proof (ms)", "token (ms)", "SmartMed (ms)"], logins],
                    ["Only the decision, with a token already given", header, decisions],
                    ["Who uses the processor (%)", ["doctors", *share], processor]], notes


tp.TESTS["T3"] = ("T3 - Load", test_load)


# ---------- The three rounds ----------
def folder_of(number):
    return base.SSI / f"results_round{number}"


def missing_in(number):
    return [name for name in tp.ORDER if not (folder_of(number) / f"{name}.json").exists()]


def old_notes():
    file = base.SSI / "results/T6.json"
    notes = json.loads(file.read_text())["notes"] if file.exists() else []
    return [text for text in notes if text.startswith("before")]


def one_round(number):
    base.title(f"ROUND {number} OF {ROUNDS} - Everything is switched off and on again")
    tp.RESULTS = folder_of(number)
    base.stop_all()
    tp.prepare()
    normal_fabric()
    tp.environment()
    failed = []
    for name in missing_in(number):
        title, test = tp.TESTS[name]
        base.title(f"{title} (round {number})")
        checks, tables, notes = test()
        if name == "T6" and not any(text.startswith("before") for text in notes):
            notes = [*old_notes(), *notes]
        tp.save_result(name, title, checks, tables, notes)
        failed += [row for row in checks if row[1] != str(row[2])]
    base.say("OK" if not failed else "WARN", f"round {number} finished, checks that failed: {len(failed)}")


def to_number(cell):
    try:
        return float(str(cell).strip(" s%"))
    except ValueError:
        return None


def test_rounds():
    checks, rows = [], []
    wanted = ("mean (ms)", "per second", "CPU", "works again after (s)")
    data = {name: [json.loads((folder_of(number) / f"{name}.json").read_text()) for number in range(1, ROUNDS + 1)]
            for name in tp.ORDER}
    for name in sorted(data):
        for place, (title, header, first) in enumerate(data[name][0]["tables"]):
            for line, row in enumerate(first):
                for column, unit in enumerate(header):
                    values = [to_number(one["tables"][place][2][line][column]) for one in data[name]]
                    if unit not in wanted or None in values:
                        continue
                    mean = statistics.fmean(values)
                    spread = 100 * (max(values) - min(values)) / mean if mean else 0
                    label = f"{row[0]} together" if name == "T3" else row[0]
                    rows.append([name, title, label, unit, *values, round(mean, 2), round(margin(values), 2), f"{spread:.0f}%"])
    for number in range(ROUNDS):
        results = [row for name in data for row in data[name][number]["checks"]]
        good = sum(row[1] == row[2] for row in results)
        tp.check(checks, f"round {number + 1}, checks passed", str(len(results)), good)
    header = ["test", "table", "what", "unit", *(f"round {number}" for number in range(1, ROUNDS + 1)),
              "mean", "95% CI (+/-)", "max - min"]
    return checks, [["The rounds compared", header, rows]], []


# ---------- Changing the wait of Fabric ----------
def translate(action, kind, source, target=None):
    command = [tp.fabric_samples() / "bin/configtxlator", action, "--type", kind, "--input", source]
    return tp.output(*command, *(["--output", target] if target else []))


def fabric_config():
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "block.pb"
        tp.peer(1, "channel", "fetch", "config", file, "-c", "mychannel")
        return json.loads(translate("proto_decode", "common.Block", file))["data"]["data"][0]["payload"]["data"]["config"]


def wait_of(config):
    return config["channel_group"]["groups"]["Orderer"]["values"]["BatchTimeout"]["value"]


def set_wait(wanted):
    old = fabric_config()
    if wait_of(old)["timeout"] == wanted:
        return
    new = copy.deepcopy(old)
    wait_of(new)["timeout"] = wanted
    samples = tp.fabric_samples()
    orderer = samples / "test-network/organizations/ordererOrganizations/example.com"
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        for file, config in (("old", old), ("new", new)):
            (folder / f"{file}.json").write_text(json.dumps(config))
            translate("proto_encode", "common.Config", folder / f"{file}.json", folder / f"{file}.pb")
        tp.output(samples / "bin/configtxlator", "compute_update", "--channel_id", "mychannel",
                  "--original", folder / "old.pb", "--updated", folder / "new.pb", "--output", folder / "change.pb")
        change = json.loads(translate("proto_decode", "common.ConfigUpdate", folder / "change.pb"))
        (folder / "request.json").write_text(json.dumps({"payload": {
            "header": {"channel_header": {"channel_id": "mychannel", "type": 2}},
            "data": {"config_update": change}}}))
        translate("proto_encode", "common.Envelope", folder / "request.json", folder / "request.pb")
        env = {"FABRIC_CFG_PATH": str(samples / "config"), "CORE_PEER_LOCALMSPID": "OrdererMSP",
               "CORE_PEER_MSPCONFIGPATH": str(orderer / "users/Admin@example.com/msp")}
        tp.output(samples / "bin/peer", "channel", "update", "-f", folder / "request.pb", "-c", "mychannel",
                  "-o", "localhost:7050", "--ordererTLSHostnameOverride", "orderer.example.com", "--tls",
                  "--cafile", orderer / "orderers/orderer.example.com/tls/ca.crt", env=env)
    base.wait_for(f"Fabric is changing its wait to {wanted}",
                  lambda: wait_of(fabric_config())["timeout"] == wanted, 30)


def to_ms(wait):
    return float(wait[:-2]) if wait.endswith("ms") else 1000 * float(wait[:-1])


# ---------- The second bridge ----------
def build_gateway():
    program = GATEWAY / "ponte_gateway"
    if program.exists() and program.stat().st_mtime > (GATEWAY / "main.go").stat().st_mtime:
        base.say("SKIP", "the SDK bridge is already compiled")
        return
    base.run(["go", "build", "-mod=mod", "-o", program, "."], GATEWAY)
    base.say("OK", "the SDK bridge is compiled")


def close_bridge():
    if base.port_open(9090) and not base.stop_service("bridge"):
        base.fail("you started the bridge by hand: close it with Ctrl+C, then run this again")


def sdk_bridge(mode, key=None):
    close_bridge()
    env = {**base.read_env(base.KIT / "smartmed.env"), "MODE": mode, "CODE_KEY": str(key or "")}
    base.start_service("bridge", 9090, [GATEWAY / "ponte_gateway"], GATEWAY, env)
    base.wait_for("the SDK bridge is starting", lambda: base.port_open(9090), 30)
    for _ in range(3):
        ask_bridge(tp.ALICE)
    last_block()


def ask_bridge(email):
    data = urllib.parse.urlencode({"email": email}).encode()
    with urllib.request.urlopen(base.BRIDGE, data, timeout=60) as answer:
        return answer.read().decode().strip(), float(answer.headers["Fabric-Milliseconds"])


def close_sdk_bridge():
    pid = base.running_pid("bridge")
    if pid and "ponte_gateway" in Path(f"/proc/{pid}/cmdline").read_text():
        base.stop_service("bridge")


def normal_bridge():
    close_sdk_bridge()
    base.start_smartmed()


def normal_fabric():
    set_wait(NORMAL_WAIT)
    base.say("OK", f"Fabric waits {NORMAL_WAIT}, as in the official test network")


# ---------- Blocks ----------
def last_block():
    time.sleep(to_ms(NORMAL_WAIT) / 1000 + 0.5)


def new_blocks(before):
    last_block()
    return [tp.read_block(number) for number in range(before, tp.chain(1)["height"])]


def block_size(number):
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "block.pb"
        tp.peer(1, "channel", "fetch", str(number), file, "-c", "mychannel")
        return file.stat().st_size


# ---------- T7: shorter waits of Fabric ----------
def test_waits():
    checks, notes, raw, one, many = [], [], [], [], []
    try:
        for wait in WAITS:
            base.write(f"\n  Fabric waits {wait}")
            set_wait(wait)
            tp.check(checks, f"wait written on the channel, {wait}", wait, wait_of(fabric_config())["timeout"])
            tp.login(tp.ALICE)
            results, before = [], tp.chain(1)["height"]
            for turn in range(WAIT_RUNS):
                result, times, answer = tp.login(tp.ALICE)
                results.append(result)
                raw += [[to_ms(wait), step, turn + 1, round(value, 1)] for step, value in times.items()]
            alone = tp.chain(1)["height"] - before
            tp.check(checks, f"logins that ended well, {wait}", str(WAIT_RUNS), results.count("200"))
            total = [row[3] for row in raw if row[:2] == [to_ms(wait), "total"]]
            smartmed = [row[3] for row in raw if row[:2] == [to_ms(wait), "smartmed"]]
            identity = statistics.fmean(total) - statistics.fmean(smartmed)
            if wait == WAITS[0]:
                work = statistics.fmean(smartmed) - to_ms(wait)
                first = identity
            predicted = first + work + to_ms(wait)
            one.append([wait, *summary(total)[:4], round(identity), round(statistics.fmean(smartmed)),
                        f"{100 * identity / statistics.fmean(total):.0f}%", round(predicted),
                        f"{100 * (statistics.fmean(total) / predicted - 1):+.1f}%"])
            base.say("INFO", f"{wait}: one login takes {one[-1][2]} ms, the prediction was {one[-1][8]} ms, {alone} blocks")

            token, before = answer["access_token"], tp.chain(1)["height"]
            begin, end = time.perf_counter(), time.perf_counter() + SECONDS / 2

            def app(_):
                done = []
                while time.perf_counter() < end:
                    done.append(tp.timed(tp.open_smartmed, token))
                return done

            with ThreadPoolExecutor(5) as pool:
                answers = [answer for group in pool.map(app, range(5)) for answer in group]
            seconds = time.perf_counter() - begin
            blocks = range(before, tp.chain(1)["height"])
            size = statistics.fmean(block_size(number) for number in blocks) * len(blocks) / len(answers)
            values = summary([value for _, value in answers])
            many.append([wait, len(answers), sum(result != "200" for result, _ in answers),
                         f"{len(answers) / seconds:.2f}", values[1], values[5], len(blocks),
                         f"{len(answers) / len(blocks):.1f}", f"{size / 1024:.1f}"])
            base.say("INFO", f"{wait}, 5 apps: {many[-1][3]} decisions per second, {many[-1][7]} in each block")
    finally:
        normal_fabric()
    tp.save_csv("waits.csv", ["wait_ms", "step", "turn", "ms"], raw)
    tp.check(checks, "errors with 5 apps", "0", sum(row[2] for row in many))
    tp.check(checks, "wait written on the channel, at the end", NORMAL_WAIT, wait_of(fabric_config())["timeout"])
    return checks, [
        ["One login, for each wait", ["wait", *tp.STATS[:4], "SSI + Keycloak (ms)", "SmartMed (ms)", "SSI share",
                                      "predicted (ms)", "difference"], one],
        ["Five apps together, for each wait", ["wait", "requests", "errors", "per second", "mean (ms)", "p95", "blocks",
                                               "decisions in a block", "KB for each decision"], many]], notes


# ---------- T8: read, send or write? ----------
def test_modes():
    checks, notes, raw, table = [], [], [], []
    build_gateway()
    try:
        for mode, meaning in MODES.items():
            base.write(f"\n  Bridge with the SDK: {meaning}")
            sdk_bridge(mode)
            turns = WRITTEN if mode == "write" else IN_A_ROW
            before, good = tp.chain(1)["height"], 0
            for turn in range(turns):
                (answer, inside), whole = tp.timed(ask_bridge, tp.ALICE)
                good += answer == "true"
                raw += [[mode, "Fabric", turn + 1, inside], [mode, "bridge", turn + 1, round(whole, 3)]]
            token = None
            for turn in range(turns):
                if turn % 200 == 0:
                    token = tp.login(tp.ALICE)[2]["access_token"]
                    extra = turn // 200 + 1
                result, whole = tp.timed(tp.open_smartmed, token)
                good += result == "200"
                raw.append([mode, "SmartMed", turn + 1, round(whole, 3)])
            tp.check(checks, f"{mode}: answers that say yes", str(2 * turns), good)
            written = sum(len(rows) for rows in new_blocks(before))
            tp.check(checks, f"{mode}: transactions on the blockchain",
                     "0" if mode == "read" else str(2 * turns + extra), written)
            for layer in ("Fabric", "bridge", "SmartMed"):
                values = summary([row[3] for row in raw if row[:2] == [mode, layer]])
                table.append([meaning, layer, *values])
                base.say("INFO", f"{layer}: {values[1]} ms, median {values[4]} ms")
    finally:
        normal_bridge()
    tp.save_csv("modes.csv", ["mode", "layer", "turn", "ms"], raw)
    times = {(row[0], row[1]): row[6] for row in table}
    tp.note(notes, "the article of the colleagues says about 13 ms, with 1000 requests in a row on the same test network")
    for meaning in MODES.values():
        tp.note(notes, f"{meaning}: SmartMed answers in {times[meaning, 'SmartMed']} ms (median), "
                       f"Fabric alone in {times[meaning, 'Fabric']} ms")
    return checks, [["Three ways to ask the smart contract", ["way", "measured at", *tp.STATS], table]], notes


# ---------- T9: random arrivals ----------
def arrivals(rate, work):
    chance = random.Random(f"arrivals {rate}")
    moments, moment = [], chance.expovariate(rate)
    while moment < ARRIVAL_SECONDS or len(moments) < 2:
        moments.append(moment)
        moment += chance.expovariate(rate)
    start = time.perf_counter()

    def one(moment):
        result = work()
        return moment, result, (time.perf_counter() - start - moment) * 1000

    with ThreadPoolExecutor(200) as pool:
        people = []
        for moment in moments:
            time.sleep(max(0, start + moment - time.perf_counter()))
            people.append(pool.submit(one, moment))
        return [person.result() for person in people]


def test_arrivals():
    checks, raw, tables = [], [], {"decision": [], "login": []}
    with many_doctors(max(DOCTORS)) as doctors:
        free = queue.Queue()
        for doctor in doctors:
            free.put(doctor)

        def enter():
            email, connection = free.get()
            try:
                return tp.login(email, 0.05, connection)[0]
            finally:
                free.put((email, connection))

        try:
            for wait in (WAITS[0], WAITS[2]):
                set_wait(wait)
                for kind, rates in (("decision", RATES), ("login", LOGIN_RATES)):
                    for rate in rates:
                        token = tp.login(tp.ALICE)[2]["access_token"]
                        work = enter if kind == "login" else lambda: tp.open_smartmed(token)
                        before = tp.chain(1)["height"]
                        answers = arrivals(rate, work)
                        blocks = tp.chain(1)["height"] - before
                        errors = sum(result != "200" for _, result, _ in answers)
                        values = summary([value for *_, value in answers])
                        tables[kind].append([wait, rate, len(answers), errors, *values[1:], blocks,
                                             f"{len(answers) / max(blocks, 1):.1f}"])
                        raw += [[to_ms(wait), kind, rate, round(moment, 3), result, round(value, 1)]
                                for moment, result, value in answers]
                        base.say("INFO", f"wait {wait}, {rate} {kind}s per second: {len(answers)} arrived, "
                                         f"mean {values[1]} ms, p95 {values[5]} ms, {errors} errors")
                        tp.until_it_works()
        finally:
            normal_fabric()
    tp.save_csv("arrivals.csv", ["wait_ms", "kind", "rate", "arrival_s", "result", "ms"], raw)
    for kind, rows in tables.items():
        tp.check(checks, f"errors in the {kind}s", "0", sum(row[3] for row in rows))
    header = ["wait", "arrivals per second", "arrived", "errors", *tp.STATS[1:], "blocks", "decisions in a block"]
    return checks, [["Decisions that arrive at random", header, tables["decision"]],
                    ["Logins that arrive at random", header, tables["login"]]], []


# ---------- T10: far machines ----------
def traffic_control(container, *command):
    return subprocess.run(["docker", "run", "--rm", "--network", f"container:{container}", "--cap-add", "NET_ADMIN",
                           "ssi-tc", "tc", "qdisc", *command], capture_output=True, text=True)


def build_traffic_control():
    if subprocess.run(["docker", "image", "inspect", "ssi-tc"], capture_output=True).returncode == 0:
        base.say("SKIP", "the image with the program tc is already here")
        return
    recipe = "FROM alpine:3.21\nRUN apk add --no-cache iproute2\n"
    done = subprocess.run(["docker", "build", "-t", "ssi-tc", "-"], input=recipe, capture_output=True, text=True)
    if done.returncode != 0:
        base.fail(f"the image with the program tc was not created: {done.stderr[-300:]}")
    base.say("OK", "image with the program tc created")


def move_away(places, delay):
    for container in places:
        done = traffic_control(container, "replace", "dev", "eth0", "root", "netem", "delay", f"{delay}ms")
        if done.returncode != 0:
            base.fail(f"the network of {container} does not accept a delay: {done.stderr.strip()[-200:]}")


def bring_back(places):
    for container in places:
        traffic_control(container, "del", "dev", "eth0", "root")


def round_trip(container):
    address = tp.output("docker", "inspect", container, "-f",
                        "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}").split()[0]
    answer = tp.output("docker", "run", "--rm", "--network", "host", "ssi-tc", "ping", "-c", "5", "-q", address)
    return float(re.search(r"= ([\d.]+)/", answer).group(1))


def listening(container, port):
    done = subprocess.run(["docker", "exec", container, "cat", "/proc/net/tcp", "/proc/net/tcp6"],
                          capture_output=True, text=True)
    lines = [line.split() for line in done.stdout.splitlines()]
    return any(line[1].endswith(f":{port:04X}") and line[3] == "0A" for line in lines)


def sleeping_nodes():
    return [name for name, port in FAR["the Indy ledger"].items() if not listening(name, port)]


def wake_the_nodes():
    for _ in range(3):
        asleep = sleeping_nodes()
        if not asleep:
            base.say("OK", "all the Indy nodes are listening")
            return
        for name in asleep:
            log = subprocess.run(["docker", "logs", "--tail", "1", name], capture_output=True, text=True)
            base.say("NOTE", f"{name} does not listen, I restart it")
            base.say("INFO", f"the last line of its log: {(log.stdout + log.stderr).strip()}")
        tp.output("docker", "restart", *asleep)
        end = time.monotonic() + 60
        while sleeping_nodes() and time.monotonic() < end:
            time.sleep(1)
    base.say("WARN", f"still not listening: {', '.join(sleeping_nodes())}. The ledger works also without one node")


def saved_distances():
    file = PAPER / "far.csv"
    if (PAPER / "T10.json").exists() or not file.exists():
        return []
    with open(file, newline="") as source:
        rows = list(csv.reader(source))[1:]
    return [[row[0], int(row[1]), row[2], int(row[3]), float(row[4]), row[5]] for row in rows]


def far_logins(raw, who, delay):
    tp.login(tp.ALICE)
    for turn in range(FAR_LOGINS):
        result, times, _ = tp.login(tp.ALICE)
        raw += [[who, delay, step, turn + 1, round(value, 1), result] for step, value in times.items()]
    tp.save_csv("far.csv", ["who", "delay_ms", "step", "turn", "ms", "result"], raw)


def test_far():
    checks, table, trips, raw = [], [], [], saved_distances()
    build_traffic_control()
    every = {name: port for places in FAR.values() for name, port in places.items()}
    bring_back(every)

    def measured(who, delay):
        return [row[5] for row in raw if row[:3] == [who, delay, "total"]]

    def well(who, delay):
        where = f"{who} is {delay} ms far" if delay else "nobody is far"
        tp.check(checks, f"{where}, logins that ended well", str(FAR_LOGINS), measured(who, delay).count("200"))

    if not measured("nobody", 0):
        far_logins(raw, "nobody", 0)
    well("nobody", 0)
    try:
        for who, places in {**FAR, "everybody": every}.items():
            for delay in DELAYS:
                if measured(who, delay):
                    base.say("SKIP", f"{who} is {delay} ms far: measured before the stop")
                else:
                    move_away(places, delay)
                    real = round_trip(next(iter(places)))
                    tp.check(checks, f"{who} is {delay} ms far, the delay is real", "yes",
                             "yes" if delay <= real < 1.3 * delay + 5 else f"no, {real:.0f} ms")
                    far_logins(raw, who, delay)
                    bring_back(places)
                well(who, delay)
    finally:
        bring_back(every)
    tp.check(checks, "Indy nodes that are listening, at the end", str(len(tp.NODES)), len(tp.NODES) - len(sleeping_nodes()))
    steps = list(dict.fromkeys(row[2] for row in raw))

    def mean(who, delay, step):
        return statistics.fmean(row[4] for row in raw if row[:3] == [who, delay, step])

    near = {step: mean("nobody", 0, step) for step in steps}
    table.append(["nobody", 0, *(round(near[step]) for step in steps)])
    for who in [*FAR, "everybody"]:
        table += [[who, delay, *(round(mean(who, delay, step)) for step in steps)] for delay in DELAYS]
        points = [0, *DELAYS]
        slopes = [statistics.linear_regression(
            points, [near[step], *(mean(who, delay, step) for delay in DELAYS)]).slope for step in steps]
        trips.append([who, *(f"{round(slope, 1) + 0:.1f}" for slope in slopes)])
        base.say("INFO", f"{who}: every login pays the distance {trips[-1][-1]} times")
    return checks, [["Mean time of a login (ms), for each distance", ["who is far", "round trip (ms)", *steps], table],
                    ["How many times a login pays the distance", ["who is far", *steps], trips]], []


# ---------- T11: a code instead of the email ----------
def code_of(email):
    name, domain = email.split("@")
    return hmac.new(CODE_KEY.read_bytes(), email.encode(), hashlib.sha256).hexdigest()[:16] + "@" + domain


def test_codes():
    checks, notes, raw, table, blocks = [], [], [], [], []
    build_gateway()
    if not CODE_KEY.exists():
        CODE_KEY.touch(mode=0o600)
        CODE_KEY.write_bytes(os.urandom(32))
        base.say("OK", "new secret key for the codes, in the folder stato")
    try:
        for name, key in (("email", None), ("code", CODE_KEY)):
            base.write(f"\n  On the blockchain: the {name}")
            sdk_bridge("read", key)
            times = [ask_bridge(tp.ALICE)[1] for _ in range(IN_A_ROW)]
            raw += [[name, turn + 1, value] for turn, value in enumerate(times)]
            table.append([name, *summary(times)])
            sdk_bridge("write", key)
            tokens = {email: tp.login(email)[2]["access_token"] for email in (tp.ALICE, tp.BOB)}
            before = tp.chain(1)["height"]
            asked = [tp.ALICE, tp.BOB] * (CODES // 2)
            answers = [tp.open_smartmed(tokens[email]) for email in asked]
            rows = [row for block in new_blocks(before) for row in block]
            blocks += [[name, *row] for row in rows]
            tp.check(checks, f"{name}: answers of SmartMed", "200 403", " ".join(dict.fromkeys(answers)))
            decisions = [row[4] for row in rows]
            tp.check(checks, f"{name}: same decisions on the blockchain", "yes",
                     "yes" if decisions == ["true" if status == "200" else "false" for status in answers] else "no")
            clear = sum(email in row[3] for row in rows for email in (tp.ALICE, tp.BOB))
            tp.check(checks, f"{name}: transactions with an email in clear", str(CODES if key is None else 0), clear)
    finally:
        normal_bridge()
    written = [row[4] for row in blocks if row[0] == "code"]
    tp.check(checks, "with the key, the hospital finds the accesses of the doctor", str(CODES // 2),
             written.count(code_of(tp.ALICE)))
    known = [tp.ALICE, tp.BOB, tp.CARLA["email"], *(f"doctor{number}@midiacom.uff.br" for number in range(1, 21))]
    guesses = {hashlib.sha256(email.encode()).hexdigest()[:16] for email in known}
    tp.check(checks, "without the key, names found with the list of the doctors", "0",
             sum(code.split("@")[0] in guesses for code in written))
    tp.note(notes, f"the code costs {table[1][2] - table[0][2]:+.1f} ms, on a read of {table[0][2]} ms")
    tp.save_csv("codes.csv", ["on_the_blockchain", "turn", "ms"], raw)
    header = ["block", "time", "transaction", "who", "decision", "event", "signatures", "state"]
    tp.save_csv("code_blocks.csv", ["on_the_blockchain", *header], blocks)
    return checks, [["Time of one read, with the email and with the code", ["on the blockchain", *tp.STATS], table],
                    ["What the blockchain remembers now", ["version", "block", "who", "decision", "event"],
                     [[row[0], row[1], row[4], row[5], row[6]] for row in blocks]]], notes


# ---------- Main ----------
NEW = {
    "T07": ("T7 - Shorter waits of Fabric", test_waits, 5), "T08": ("T8 - Read, send or write?", test_modes, 6),
    "T09": ("T9 - Random arrivals", test_arrivals, 26), "T11": ("T11 - A code instead of the email", test_codes, 3),
    "T10": ("T10 - Far machines", test_far, 13),
}


def choose(words):
    rounds = [number for number in range(1, ROUNDS + 1) if missing_in(number)]
    if not words:
        return rounds, [name for name in NEW if not (PAPER / f"{name}.json").exists()]
    if words == ["round"]:
        return rounds[:1], []
    names = [f"T{int(word[1:]):02}" if word[0] == "T" and word[1:].isdigit() else word for word in words]
    if not set(names) <= set(NEW):
        sys.exit("usage: python3 test_paper2.py [round | T7 T8 T9 T10 T11]")
    return [], [name for name in NEW if name in names]


def only_one():
    base.LOGS.mkdir(parents=True, exist_ok=True)
    lock = open(base.LOGS / "test_paper2.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("test_paper2.py is already running: this second one stops here, and the first one goes on")
    return lock


def main():
    rounds, names = choose(sys.argv[1:])
    start = time.monotonic()
    base.title("PLAN")
    minutes = 28 * len(rounds) + sum(NEW[name][2] for name in names)
    base.say("INFO", f"rounds to do: {rounds or 'none'}")
    base.say("INFO", f"new tests to do: {', '.join(NEW[name][0] for name in names) or 'none'}")
    base.say("INFO", f"about {minutes} minutes. If it stops, run it again: it starts from what is missing")
    for number in rounds:
        one_round(number)
    results = []
    complete = not any(missing_in(number) for number in range(1, ROUNDS + 1))
    if complete:
        base.title("The three rounds together")
        together = test_rounds()
    PAPER.mkdir(exist_ok=True)
    tp.RESULTS, tp.ORDER = PAPER, ["T00", *NEW]
    if complete:
        tp.save_result("T00", "Rounds - The three rounds together", *together)
        results += together[0]
    if names:
        close_sdk_bridge()
        tp.prepare()
        normal_fabric()
        wake_the_nodes()
        tp.environment()
    for name in names:
        title, test, _ = NEW[name]
        base.title(title)
        checks, tables, notes = test()
        tp.save_result(name, title, checks, tables, notes)
        results += checks
    base.title("FINAL REPORT")
    for name, expected, result in results:
        outcome = "PASS" if expected == result else "FAILED"
        base.write(f"  {name:<62}{expected:<10}{result:<16}{outcome}")
    passed = sum(expected == result for _, expected, result in results)
    base.write(f"\n  {passed} checks passed out of {len(results)}, in {(time.monotonic() - start) / 60:.0f} minutes")
    base.write(f"  Tables and numbers: {PAPER / 'summary.md'}")
    base.write(f"  Full log of this run: {base.RUN_LOG}")


if __name__ == "__main__":
    try:
        with only_one():
            main()
    except KeyboardInterrupt:
        base.fail("stopped by you (Ctrl+C): run the script again, it starts from what is missing")
