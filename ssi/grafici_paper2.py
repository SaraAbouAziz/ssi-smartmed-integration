#!/usr/bin/env python3
"""Draws the charts of the next tests, from the results of test_paper2.py.

python3 grafici_paper2.py             reads results_paper, and results_round1, 2, 3
python3 grafici_paper2.py FOLDER      reads another folder in place of results_paper

Each chart is saved twice in FOLDER/figures: .pdf for the paper, .png with a title.
Charts 01-16 are in grafici_paper.py. Colors, fonts and signature are in stile_grafici.py.
"""
import csv
import random
import statistics
import sys
from pathlib import Path

import stile_grafici as style
from grafici_paper import number, read_summary
from stile_grafici import BLACK, BLUE, DARK, GRAY, LIGHT, NAVY

# ---------- What can be changed ----------
COLLEAGUES = 13                             # chart 22: milliseconds in the article of the colleagues
SHOWN = 1                                   # chart 25: logins per second to show one by one
SSI, KEYCLOAK, FABRIC = NAVY, BLUE, GRAY    # blue: who are you?   gray: can you enter?
SEEN = [("T2", "total", "One login"), ("T2", "proof", "Proof of the license"), ("T2", "token", "Keycloak"),
        ("T2", "smartmed", "SmartMed + Fabric"), ("T2", "proof, license that cannot be revoked", "Proof, no revocation"),
        ("T2", "token with a password (before the SSI)", "Token with a password"),
        ("T2", "smart contract, only read (query)", "Smart contract, only read"),
        ("T2", "smart contract, written in a block (bridge)", "Smart contract, written"),
        ("T5", "issue a license", "Issue a license"), ("T5", "revoke and publish on the ledger", "Revoke a license")]


# ---------- Read the results ----------
def read_csv(name):
    with open(FOLDER / name, newline="") as file:
        return list(csv.DictReader(file))


def milliseconds(wait):
    return float(wait[:-2]) if wait.endswith("ms") else 1000 * float(wait[:-1])


def rounds_of(title, key, column):
    values = {}
    for tables in ROUNDS:
        for row in tables["T3", title]:
            values.setdefault(number(row[key]), []).append(number(row[column]))
    return values


def three_rounds():
    if len(ROUNDS) < 2:
        raise KeyError("rounds")
    row = max(ROUNDS[0]["T3", "Only the decision, with a token already given"], key=lambda row: number(row["requests"]))
    seconds = (number(row["requests"]) - number(row["errors"])) / number(row["per second"])
    return f"mean of {len(ROUNDS)} rounds, {seconds:.0f} seconds each time"


def ends(values):
    mean = statistics.fmean(values)
    return [[max(0, mean - min(values))], [max(0, max(values) - mean)]]


# ---------- Charts: the three rounds ----------
def draw_rounds():
    three_rounds()
    rows = {(row["test"], row["what"]): row for row in TABLES["Rounds", "The rounds compared"] if row["unit"] == "mean (ms)"}
    figure, axis = style.sheet(2.8)
    worst = 0
    for place, (test, what, _) in enumerate(SEEN):
        row = rows[test, what]
        mean = number(row["mean"])
        changes = [100 * (number(row[f"round {turn}"]) / mean - 1) for turn in range(1, len(ROUNDS) + 1)]
        worst = max(worst, *map(abs, changes))
        axis.plot([min(changes), max(changes)], [place, place], color=BLACK, linewidth=0.8, zorder=1)
        axis.scatter(changes, [place] * len(changes), s=26, marker="s", color=GRAY, edgecolor=BLACK, linewidth=0.6, zorder=2)
    edge = max(1.25 * worst, 2)
    for place, (test, what, _) in enumerate(SEEN):
        style.value(axis, 1.25 * edge, place, f"{number(rows[test, what]['mean']):,.0f} ms", "left")
    style.dotted(axis, 0, across=False)
    axis.set_xlim(-edge, 1.25 * edge)
    axis.xaxis.set_major_formatter(lambda change, _: f"{change:+.0f}" if change else "0")
    axis.grid(axis="x")
    style.panel(axis, "Distance of each round from the mean", "%")
    style.names_on_y(axis, [name for *_, name in SEEN])
    return figure, f"{len(ROUNDS)} rounds: the largest distance from the mean is {worst:.0f}%", "measured", "one square: one round", (
        f"Each square is the mean of one complete round of tests; everything was switched off and on again before each "
        f"round. On the right, the mean of the {len(ROUNDS)} rounds.")


def draw_load():
    note = three_rounds()
    names = [("Complete login", "Complete logins, each doctor with his Holder", BLACK),
             ("Only the decision", "Only the decision, with a token already given", FABRIC)]
    panels = [("per second", "Speed", "per second"), ("mean (ms)", "Waiting time", "ms"), ("CPU", "Processor", "%")]
    figure, axes = style.sheet(2.4, columns=3)
    for axis, (column, title, unit), letter in zip(axes, panels, "ABC"):
        for name, table, color in names:
            values = rounds_of(table, "at the same time", column)
            axis.plot(list(values), [statistics.fmean(group) for group in values.values()], color=color, marker="s",
                      markersize=4.5, label=name)
            for people, group in values.items():
                axis.errorbar(people, statistics.fmean(group), yerr=ends(group), color=color, capsize=2.5, linewidth=0.8)
        axis.set(xlabel="people at the same time", xticks=[1, 5, 10, 20], xlim=(0, 21.5))
        axis.set_ylim(0, 108 if unit == "%" else axis.get_ylim()[1] * 1.25)
        axis.yaxis.set_major_formatter("{x:,.0f}")
        axis.grid(axis="y")
        style.panel(axis, title, unit, letter)
    axes[0].legend(loc="upper left", borderaxespad=0)
    speed = rounds_of(names[0][1], "at the same time", "per second")
    best = max(speed, key=lambda people: statistics.fmean(speed[people]))
    return figure, f"The load: up to {statistics.fmean(speed[best]):.1f} logins per second", "measured", note, (
        f"Everybody repeats the operation without a pause, all together. The vertical marks go from the lowest to the "
        f"highest round. The most logins per second, {statistics.fmean(speed[best]):.1f}, come with {best:.0f} doctors.")


def draw_bottleneck():
    note = three_rounds()
    title = "Complete logins, each doctor with his Holder"
    whole, token, decision = (rounds_of(title, "at the same time", column)
                              for column in ("mean (ms)", "token (ms)", "SmartMed (ms)"))
    parts = [("SSI proof", SSI), ("Keycloak", KEYCLOAK), ("SmartMed + Fabric", FABRIC)]
    figure, axes = style.sheet(2.8, columns=2)
    shares = []
    for place, people in enumerate(whole):
        total, keycloak, fabric = (statistics.fmean(group[people]) for group in (whole, token, decision))
        times = [total - keycloak - fabric, keycloak, fabric]
        shares.append(100 * (times[0] + times[1]) / total)
        for axis, scale, limit in ((axes[0], 1, 0.06 * max(map(statistics.fmean, whole.values()))), (axes[1], 100 / total, 6)):
            bottom = 0
            for time, (_, color) in zip(times, parts):
                height = time * scale
                axis.bar(place, height, bottom=bottom, width=0.58, color=color, edgecolor="white", linewidth=1)
                if height > limit:
                    style.value(axis, place, bottom + height / 2, f"{height:,.0f}", "middle", inside=True,
                                color=style.TEXT_ON[color])
                bottom += height
    names = [f"{people:.0f}" for people in whole]
    for axis, heading, unit, letter in zip(axes, ("Mean time of one login", "Share of the same time"), ("ms", "%"), "AB"):
        axis.set_xticks(range(len(names)), names)
        axis.set_xlabel("doctors at the same time")
        axis.tick_params(axis="x", length=0)
        axis.yaxis.set_major_formatter("{x:,.0f}")
        axis.grid(axis="y")
        style.panel(axis, heading, unit, letter)
    axes[0].set_ylim(0, 1.25 * axes[0].get_ylim()[1])
    style.legend(axes[0], parts, loc="upper left", ncols=3, columnspacing=1, borderaxespad=0)
    return figure, f"SSI and Keycloak: from {shares[0]:.0f}% to {shares[-1]:.0f}% of the time", "measured", note, (
        f"SSI and Keycloak are {shares[0]:.0f}% of a login with one doctor, and {shares[-1]:.0f}% with {names[-1]} doctors "
        f"together. SSI proof includes the request and the message with the token.")


def draw_processor():
    note = three_rounds()
    title = "Who uses the processor (%)"
    parts = [("wallets of the doctors", BLACK), ("Verifier", NAVY), ("Keycloak", BLUE), ("SmartMed", DARK),
             ("Fabric", GRAY), ("Indy ledger", LIGHT)]
    values = {part: rounds_of(title, "doctors", part) for part, _ in parts}
    people = list(values["Verifier"])
    figure, axis = style.sheet(2.7)
    for place, doctors in enumerate(people):
        left = 0
        for part, color in parts:
            width = statistics.fmean(values[part][doctors])
            axis.barh(place, width, left=left, height=0.62, color=color, edgecolor="white", linewidth=1)
            if width > 4:
                style.value(axis, left + width / 2, place, f"{width:.0f}", "middle", inside=True,
                            color=style.TEXT_ON.get(color, "white"))
            left += width
    axis.set_xlim(0, 100)
    axis.grid(axis="x")
    style.panel(axis, "Share of the whole processor", "%")
    style.names_on_y(axis, ["1 doctor", *[f"{doctors:.0f} doctors" for doctors in people[1:]]])
    style.legend(axis, parts, loc="upper center", bbox_to_anchor=(0.45, -0.1), ncols=6, columnspacing=1.2)
    wallets = statistics.fmean(values["wallets of the doctors"][people[-1]])
    return figure, f"On real phones, {wallets:.0f}% of this work would leave the server", "measured", note, (
        f"In our tests everything runs on one machine, also the wallets, that in reality are on the phones of the doctors. "
        f"With {people[-1]:.0f} doctors together the wallets use {wallets:.0f}% of the whole processor.")


# ---------- Charts: the wait of Fabric ----------
def draw_waits():
    rows = TABLES["T7", "One login, for each wait"]
    parts = [("SSI + Keycloak", SSI), ("SmartMed + Fabric at work", FABRIC), ("waiting for the block", LIGHT)]
    figure, axis = style.sheet(2.2)
    for place, row in enumerate(rows):
        wait, identity = milliseconds(row["wait"]), number(row["SSI + Keycloak (ms)"])
        total, predicted = number(row["mean (ms)"]), number(row["predicted (ms)"])
        start = 0
        for time, (_, color) in zip((identity, total - identity - wait, wait), parts):
            axis.barh(place, time, left=start, height=0.5, color=color)
            start += time
        axis.plot([predicted, predicted], [place - 0.36, place + 0.36], color=BLACK, linewidth=2)
        style.value(axis, max(total, predicted), place, f"{total:,.0f} ms   SSI = {row['SSI share']}")
    axis.set_xlim(0, 1.35 * number(rows[0]["mean (ms)"]))
    axis.xaxis.set_major_formatter("{x:,.0f}")
    axis.grid(axis="x")
    style.panel(axis, "Time of one login, for each wait of Fabric", "ms")
    style.names_on_y(axis, [f"{milliseconds(row['wait']) / 1000:g} s" for row in rows])
    style.legend(axis, parts, loc="lower right", borderaxespad=0.6)
    errors = max(abs(number(row["difference"])) for row in rows)
    return figure, f"The prediction was right, with an error of at most {errors:.0f}%" if errors <= 10 else (
        f"The prediction was wrong by up to {errors:.0f}%"), "measured", "black line: what chart 05 would predict", (
        f"Mean of {rows[0]['n']} logins for each value of BatchTimeout, changed on the running channel. The black line is the "
        f"time predicted by changing only the wait; the largest difference is {errors:.0f}%.")


def draw_modes():
    rows = TABLES["T8", "Three ways to ask the smart contract"]
    ways = list(dict.fromkeys(row["way"] for row in rows))
    layers = [("Fabric", "only Fabric", GRAY), ("SmartMed", "all SmartMed", BLACK)]
    figure, axis = style.sheet(2.1)
    for place, way in enumerate(ways):
        times = {row["measured at"]: number(row["median"]) for row in rows if row["way"] == way}
        axis.plot([times["Fabric"], times["SmartMed"]], [place, place], color=BLACK, linewidth=0.8, zorder=1)
        for (layer, _, color), side in zip(layers, ("left", "right")):
            axis.scatter(times[layer], place, s=48, marker="s", color=color, zorder=2)
            style.value(axis, times[layer], place, f"{times[layer]:,.1f}" if times[layer] < 20 else f"{times[layer]:,.0f}", side)
    style.dotted(axis, COLLEAGUES, across=False)
    style.value(axis, COLLEAGUES, -0.5, f"article of the colleagues: {COLLEAGUES}", "right", color=DARK)
    axis.set(xscale="log", xlim=(0.8, 9000))
    axis.set_xticks([1, 10, 100, 1000], ["1", "10", "100", "1,000"])
    axis.minorticks_off()
    axis.grid(axis="x")
    style.panel(axis, "Time of one answer", "ms, each mark is 10 times bigger")
    style.names_on_y(axis, ways)
    style.legend(axis, [(name, color) for _, name, color in layers], loc="upper right", borderaxespad=0)
    median = {(row["way"], row["measured at"]): number(row["median"]) for row in rows}
    read, sent, written = (median[way, "SmartMed"] for way in ways)
    return figure, f"The same question: {read:.0f}, {sent:.0f} or {written:,.0f} ms", "measured", (
        f"median; in a row: {rows[0]['n']}, {rows[3]['n']} and {rows[6]['n']} requests"), (
        f"The same smart contract, asked with the official Gateway SDK in three ways. SmartMed answers in {read:.0f} ms if the "
        f"contract is only read, in {sent:.0f} ms if the transaction is sent, in {written:,.0f} ms if it waits for the block. "
        f"Dotted line: the time in the article of the colleagues, who do not say which way they use.")


def draw_mode_curves():
    rows = [row for row in read_csv("modes.csv") if row["layer"] == "SmartMed" and row["mode"] != "write"]
    figure, axis = style.sheet(2.5)
    for mode, name, color in (("read", "only read", BLACK), ("send", "sent, no wait for the block", GRAY)):
        values = sorted(float(row["ms"]) for row in rows if row["mode"] == mode)
        axis.step(values, [100 * (place + 1) / len(values) for place in range(len(values))], color=color, label=name)
    style.dotted(axis, COLLEAGUES, across=False)
    style.value(axis, COLLEAGUES, 6, f"colleagues: {COLLEAGUES}", "left", color=DARK)
    everything = sorted(float(row["ms"]) for row in rows)
    axis.set(xlim=(0, everything[int(0.985 * len(everything))]), ylim=(0, 101), xlabel="milliseconds")
    axis.grid()
    axis.legend(loc="lower right", borderaxespad=0.4)
    style.panel(axis, "Answers of SmartMed that arrived within this time", "%")
    return figure, "Not only the mean: every answer, from the fastest to the slowest", "measured", (
        f"{len(everything) // 2} requests in a row for each line"), (
        "For each time on the horizontal axis, the share of the answers that had already arrived. The slowest 1.5% is outside "
        "the chart.")


# ---------- Charts: random arrivals ----------
def perfect_fabric(rate, wait, size, people=20000):
    chance, clock, block, waits = random.Random(1), 0, [], []
    for _ in range(people):
        clock += chance.expovariate(rate)
        if block and clock >= block[0] + wait:
            waits += [block[0] + wait - arrival for arrival in block]
            block = []
        block.append(clock)
        if len(block) == size:
            waits += [clock - arrival for arrival in block]
            block = []
    return 1000 * statistics.fmean(waits)


def draw_arrivals():
    rows = TABLES["T9", "Decisions that arrive at random"]
    size = int(ENVIRONMENT["Fabric MaxMessageCount"])
    first = TABLES["T7", "One login, for each wait"][0]
    work = number(first["SmartMed (ms)"]) - milliseconds(first["wait"])
    figure, axis = style.sheet(3)
    waits = list(dict.fromkeys(row["wait"] for row in rows))
    top = 1.6 * (work + max(map(milliseconds, waits)))
    for wait, color, height in zip(waits, (BLACK, GRAY), (0.8 * top, 0.7 * top)):
        full = [row for row in rows if row["wait"] == wait and number(row["mean (ms)"]) > top]
        for row in full:
            axis.scatter(number(row["arrivals per second"]), height, s=36, marker="^", color=color)
            style.label(axis, number(row["arrivals per second"]), height,
                        f"too many: {number(row['mean (ms)']) / 1000:.0f} s", "left", color=DARK)
        mine = [row for row in rows if row["wait"] == wait and row not in full]
        rates = [number(row["arrivals per second"]) for row in mine]
        axis.errorbar(rates, [number(row["mean (ms)"]) for row in mine],
                      yerr=[number(row["95% CI (+/-)"]) for row in mine], color=color, marker="s", markersize=5,
                      linestyle="none", capsize=2.5, linewidth=0.8, label=f"at random, Fabric waits {milliseconds(wait) / 1000:g} s")
        curve = [0.5 * 40 ** (step / 40) for step in range(41)]
        axis.plot(curve, [work + perfect_fabric(rate, milliseconds(wait) / 1000, size) for rate in curve], color=color,
                  linewidth=1, linestyle=(0, (1, 1.5)))
    if ROUNDS:
        table = "Only the decision, with a token already given"
        speed, time = (rounds_of(table, "at the same time", column) for column in ("per second", "mean (ms)"))
        axis.scatter([statistics.fmean(group) for group in speed.values()], [statistics.fmean(group) for group in time.values()],
                     s=26, marker="s", color="white", edgecolor=BLACK, linewidth=1, label="everybody together (T3), Fabric waits 2 s")
    axis.set(xscale="log", xlabel="decisions that arrive in one second", xlim=(0.4, 40))
    axis.set_xticks([0.5, 1, 2, 5, 10, 20], ["0.5", "1", "2", "5", "10", "20"])
    axis.minorticks_off()
    axis.set_ylim(0, top)
    axis.yaxis.set_major_formatter("{x:,.0f}")
    axis.grid()
    axis.legend(loc="upper left", ncols=3, columnspacing=1.5, borderaxespad=0.2)
    style.panel(axis, "Mean time of a decision", "ms")
    slow, fast = (next(number(row["mean (ms)"]) for row in rows if row["wait"] == wait and row["arrivals per second"] == "1")
                  for wait in waits)
    return figure, f"One decision per second: {slow:,.0f} ms, or {fast:,.0f} ms if Fabric waits less", "measured", (
        "dotted: computed for a perfect Fabric; bars: 95% CI"), (
        f"People arrive at random (Poisson), and nobody waits for the others. Dotted line: a block closes {size} decisions, or "
        f"when the wait is over. A triangle means that the machine could not keep up. White squares: the load test, where everybody asks together.")


def draw_people():
    rows = [row for row in read_csv("arrivals.csv") if row["kind"] == "login" and number(row["rate"]) == SHOWN]
    waits = list(dict.fromkeys(row["wait_ms"] for row in rows))
    figure, axes = style.sheet(2.9, columns=2, sharey=True)
    means = []
    for axis, wait, letter in zip(axes, waits, "AB"):
        mine = [row for row in rows if row["wait_ms"] == wait]
        means.append(statistics.fmean(float(row["ms"]) for row in mine))
        for place, row in enumerate(mine):
            start, time = float(row["arrival_s"]), float(row["ms"]) / 1000
            axis.plot([start, start + time], [place, place], color=NAVY if row["result"] == "200" else BLACK,
                      linewidth=2, solid_capstyle="butt")
        axis.set(xlabel="seconds since the start", ylim=(len(mine) + 0.5, -1.5))
        axis.grid(axis="x")
        style.panel(axis, f"Fabric waits {float(wait) / 1000:g} s", f"mean {means[-1]:,.0f} ms", letter)
    axes[0].set_ylabel("doctors, in order of arrival")
    return figure, "Every line is a doctor: from the arrival to the access", "measured", (
        f"{len(rows) // len(waits)} doctors, {SHOWN} per second, at random"), (
        f"Every line starts when a doctor arrives and ends when SmartMed opens; the same arrivals in both charts. The mean "
        f"goes from {means[0]:,.0f} to {means[-1]:,.0f} ms.")


# ---------- Charts: far machines, and the code ----------
def draw_far():
    rows = TABLES["T10", "Mean time of a login (ms), for each distance"]
    trips = {row["who is far"]: row for row in TABLES["T10", "How many times a login pays the distance"]}
    near = number(rows[0]["total"])
    figure, axis = style.sheet(2.8)
    looks = dict(zip(trips, ((NAVY, "-"), (GRAY, "-"), (GRAY, (0, (3, 1.5))), (BLACK, "-"))))
    for who, (color, line) in looks.items():
        mine = [row for row in rows if row["who is far"] == who]
        points = [0, *[number(row["round trip (ms)"]) for row in mine]]
        axis.plot(points, [near, *[number(row["total"]) for row in mine]], color=color, linestyle=line, marker="s", markersize=4.5)
    lasts = sorted((number([row for row in rows if row["who is far"] == who][-1]["total"]), who) for who in trips)
    top = 1.12 * lasts[-1][0]
    height = -1
    for total, who in lasts:
        height = max(total, height + 0.075 * top)
        style.label(axis, points[-1], height, f"{who}: pays it {trips[who]['total']} times")
    axis.set(xlabel="time of a round trip on the network (ms)", xlim=(-4, 1.75 * points[-1]), ylim=(0, top), xticks=points)
    axis.yaxis.set_major_formatter("{x:,.0f}")
    axis.grid(axis="y")
    style.panel(axis, "Mean time of one login", "ms")
    return figure, f"If everybody is far, a login pays the distance {trips['everybody']['total']} times", "measured", (
        "distance added with the Linux program tc"), (
        "A delay is added on the network of one part at a time. The slope of each line is the number of round trips in one "
        "login: with it, the time on any other network can be computed.")


def draw_far_steps():
    rows = TABLES["T10", "How many times a login pays the distance"]
    steps = [("request", "Hospital asks\nfor a proof"), ("proof", "Doctor proves\nthe license"), ("token", "Keycloak\nchecks"),
             ("message", "Token to\nthe doctor"), ("smartmed", "SmartMed\n+ Fabric"), ("total", "Whole\nlogin")]
    figure, axis = style.sheet(2.2)
    for place, row in enumerate(rows):
        for x, (step, _) in enumerate(steps):
            trips = number(row[step])
            color = "white" if trips < 0.5 else LIGHT if trips < 2 else GRAY if trips < 5 else NAVY
            style.tile(axis, x, place, color, row[step] if trips >= 0.5 else "–")
    style.names_on_y(axis, [row["who is far"] for row in rows])
    style.names_on_top(axis, [name for _, name in steps])
    return figure, "Where the distance is paid", "measured", "round trips on the network, for each step", (
        "Number of round trips of each step, when one part of the system is far. Darker: more round trips. A line means less "
        "than half a round trip.")


def draw_codes():
    rows = TABLES["T11", "What the blockchain remembers now"]
    figure, axes = style.sheet(2.5, columns=2)
    counts = []
    for axis, version, title, letter in ((axes[0], "email", "Before: the email", "A"), (axes[1], "code", "Now: a code", "B")):
        mine = [row for row in rows if row["version"] == version]
        counts.append(sum(row["who"].split("@")[0] in ("medico", "ospite") for row in mine))
        for place, row in enumerate(mine):
            private = row["who"].split("@")[0] in ("medico", "ospite")
            axis.barh(place, 1, height=0.82, color=BLACK if private else LIGHT)
            style.value(axis, 0.03, place, row["who"], "middle", inside=True, ha="left", color="white" if private else BLACK)
            style.value(axis, 0.97, place, "✓" if row["decision"] == "true" else "×", "middle", inside=True, ha="right",
                        color="white" if private else BLACK, family=style.WORDS)
        axis.set(xlim=(0, 1), ylim=(len(mine) - 0.4, -0.6), xticks=[], yticks=[])
        axis.spines["bottom"].set_visible(False)
        style.panel(axis, title, f"{counts[-1]} of {len(mine)} show a person", letter)
    return figure, f"Who can be recognized on Fabric: from {counts[0]} to {counts[1]} accesses", "measured", (
        "one line: one transaction read from the blockchain"), (
        "The same accesses, written with the email and with a code. The code is always the same for the same doctor, so the "
        "hospital, that has the key, can still check the accesses; the domain stays visible, because the smart contract needs it.")


# ---------- Main ----------
CHARTS = [
    ("17_rounds", draw_rounds), ("18_load_rounds", draw_load), ("19_bottleneck_rounds", draw_bottleneck),
    ("20_processor", draw_processor), ("21_waits", draw_waits), ("22_modes", draw_modes), ("23_mode_curves", draw_mode_curves),
    ("24_arrivals", draw_arrivals), ("25_people", draw_people), ("26_far", draw_far), ("27_far_steps", draw_far_steps),
    ("28_codes", draw_codes),
]


def main():
    figures = FOLDER / "figures"
    figures.mkdir(exist_ok=True)
    captions, skipped = ["# Titles and captions of the charts 17-28", ""], 0
    for name, draw in CHARTS:
        try:
            figure, title, data, note, caption = draw()
        except FileNotFoundError as error:
            print(f"  [SKIP] {name}: {Path(error.filename).name} is not in {FOLDER}")
            skipped += 1
            continue
        except (KeyError, StopIteration):
            print(f"  [SKIP] {name}: one of its tests is still missing")
            skipped += 1
            continue
        style.save(figure, figures, name, title, data, note)
        captions += [f"## {name}", "", f"**{title}**", "", caption, ""]
        print(f"  [OK]   {name}: {title}")
    (figures / "captions2.md").write_text("\n".join(captions))
    print(f"\n  {len(CHARTS) - skipped} charts out of {len(CHARTS)} are in {figures}")


if __name__ == "__main__":
    FOLDER = Path(sys.argv[1] if len(sys.argv) > 1 else "results_paper")
    if not (FOLDER / "summary.md").exists():
        sys.exit(f"summary.md is not in {FOLDER}: run test_paper2.py first, or write the right folder")
    TABLES, NOTES = read_summary(FOLDER / "summary.md")
    ENVIRONMENT = {row["item"]: row["value"] for row in TABLES["Test environment", "Machine and versions"]}
    files = sorted(FOLDER.parent.glob("results_round*/summary.md"))
    ROUNDS = [tables for tables, _ in map(read_summary, files) if ("T3", "Who uses the processor (%)") in tables]
    main()
