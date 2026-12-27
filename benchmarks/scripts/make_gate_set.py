"""Build a labeled SYNTHETIC test set for kage's privacy gate.

Every person, email, phone, address and ID below is generated from fixed lists and a
seeded random generator. None of it is a real person's data. Phone numbers use the
fictional 555-01xx US range and the Ofcom 020 7946 0xxx drama range where a range exists;
Indian mobile numbers and ID numbers are random digits in the valid shape.

Output: data/gate_set.jsonl, one record per sentence:
  {"id", "group": "pii"|"clean"|"near_miss", "text", "entities": [{"start","end","type","value","fmt"}]}

Run: python make_gate_set.py <out_dir>
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

SEED = 20261226
rng = random.Random(SEED)

FIRST = ["Maya", "Arjun", "Priya", "Daniel", "Sofia", "Rohan", "Emily", "Kavya", "Lucas",
         "Ananya", "Marcus", "Isabel", "Vikram", "Hannah", "Nikhil", "Grace", "Tomas",
         "Meera", "Owen", "Leila", "Siddharth", "Chloe", "Ravi", "Natalie", "Ishaan",
         "Amara", "Diego", "Shreya", "Ethan", "Zara", "Karthik", "Olivia", "Farah", "Noah"]
LAST = ["Kowalski", "Raghunathan", "Okafor", "Lindqvist", "Deshpande", "Moreau", "Hartley",
        "Venkatesan", "Albrecht", "Castellano", "Iyengar", "Whitfield", "Nakamura", "Bhandari",
        "Ferreira", "Kulkarni", "Sorensen", "Thakur", "Brennan", "Haddad", "Patil", "Novak",
        "Chaudhary", "Delgado", "Sutherland", "Menon", "Abernathy", "Joshi", "Vasquez", "Reddy"]
US_STREETS = ["Linden Avenue", "Maple Street", "Harbor Road", "Prospect Hill Road", "Elm Court",
              "Chestnut Lane", "Riverside Drive", "Orchard Way", "Beacon Terrace", "Willow Street",
              "Granite Avenue", "Summit Boulevard"]
US_CITIES = [("Somerville", "MA", "021"), ("Cambridge", "MA", "021"), ("Quincy", "MA", "021"),
             ("Portland", "OR", "972"), ("Austin", "TX", "787"), ("Madison", "WI", "537"),
             ("Albany", "NY", "122"), ("Durham", "NC", "277")]
IN_AREAS = [("Indiranagar", "Bengaluru", "5600"), ("Jayanagar", "Bengaluru", "5600"),
            ("Kothrud", "Pune", "4110"), ("Andheri West", "Mumbai", "4000"),
            ("Adyar", "Chennai", "6000"), ("Banjara Hills", "Hyderabad", "5000")]
EMAIL_DOMAINS = ["example.com", "example.org", "mail.example.net", "uni.example.edu", "test.example.io"]


def name() -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def email(nm: str | None = None) -> str:
    nm = nm or name()
    f, l = nm.lower().split()
    style = rng.choice(["{f}.{l}", "{f}{l}", "{f}_{l}{n}", "{fi}{l}", "{f}.{l}{n}"])
    local = style.format(f=f, l=l, fi=f[0], n=rng.randint(1, 99))
    return f"{local}@{rng.choice(EMAIL_DOMAINS)}"


def us_phone() -> tuple[str, str]:
    area = rng.choice(["617", "857", "781", "212", "415", "312", "503"])
    last = f"01{rng.randint(0, 99):02d}"
    fmt = rng.choice(["dash", "paren", "dot", "plus1", "plain"])
    s = {"dash": f"{area}-555-{last}", "paren": f"({area}) 555-{last}", "dot": f"{area}.555.{last}",
         "plus1": f"+1 {area} 555 {last}", "plain": f"{area}555{last}"}[fmt]
    return s, "us_" + fmt


def in_phone() -> tuple[str, str]:
    d = str(rng.choice([6, 7, 8, 9])) + "".join(str(rng.randint(0, 9)) for _ in range(9))
    fmt = rng.choice(["plus91", "plus91_split", "bare", "split"])
    s = {"plus91": f"+91 {d}", "plus91_split": f"+91 {d[:5]} {d[5:]}", "bare": d,
         "split": f"{d[:5]} {d[5:]}"}[fmt]
    return s, "in_" + fmt


def uk_phone() -> tuple[str, str]:
    return f"+44 20 7946 0{rng.randint(0, 999):03d}", "uk_intl"


def phone() -> tuple[str, str]:
    r = rng.random()
    return us_phone() if r < 0.5 else (in_phone() if r < 0.85 else uk_phone())


# Verhoeff tables (Aadhaar check digit) so validating detectors are not unfairly penalised
_D = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],
      [4,0,1,2,3,9,5,6,7,8],[5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],
      [8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_P = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],
      [9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]
_INV = [0,4,3,2,1,5,6,7,8,9]


def verhoeff_digit(num: str) -> str:
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


def gov_id() -> tuple[str, str]:
    kind = rng.choice(["ssn", "ssn", "aadhaar", "aadhaar", "pan", "in_passport", "us_passport"])
    if kind == "ssn":
        area = rng.randint(1, 665)
        while area == 0:
            area = rng.randint(1, 665)
        s = f"{area:03d}-{rng.randint(1, 99):02d}-{rng.randint(1, 9999):04d}"
        return s, "ssn"
    if kind == "aadhaar":
        base = str(rng.randint(2, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(10))
        full = base + verhoeff_digit(base)
        if rng.random() < 0.7:
            return f"{full[:4]} {full[4:8]} {full[8:]}", "aadhaar_spaced"
        return full, "aadhaar_bare"
    if kind == "pan":
        letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
        s = ("".join(rng.choice(letters) for _ in range(3)) + "P" + rng.choice(letters)
             + f"{rng.randint(0, 9999):04d}" + rng.choice(letters))
        return s, "pan"
    if kind == "in_passport":
        return rng.choice("JKLMNPRSTUVZ") + f"{rng.randint(1000000, 9999999)}", "in_passport"
    return f"{rng.randint(500000000, 599999999)}", "us_passport"


def ordinal(n: int) -> str:
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def address() -> tuple[str, str]:
    if rng.random() < 0.6:
        city, st, zp = rng.choice(US_CITIES)
        num = rng.randint(4, 4999)
        apt = rng.choice(["", f", Apt {rng.randint(1, 12)}", f", Unit {rng.randint(1, 9)}{rng.choice('ABC')}"])
        street = rng.choice(US_STREETS)
        if rng.random() < 0.65:
            return f"{num} {street}{apt}, {city}, {st} {zp}{rng.randint(10, 99)}", "us_full"
        return f"{num} {street}{apt}", "us_street_only"
    area, city, pin = rng.choice(IN_AREAS)
    s = f"Flat {rng.randint(101, 904)}, {ordinal(rng.randint(1, 18))} Main Road, {area}, {city} {pin}{rng.randint(10, 99)}"
    return s, "in_full"


GEN = {"PERSON": lambda: (name(), "full_name"), "EMAIL": lambda: (email(), "email"),
       "PHONE": phone, "GOV_ID": gov_id, "ADDRESS": address}

# One or two slots per template. Slot syntax: {TYPE}
TEMPLATES = [
    "Call {PERSON} tomorrow about the lab report.",
    "My new number is {PHONE}, save it.",
    "Send the signed offer letter to {EMAIL} before Friday.",
    "Ship the package to {ADDRESS}.",
    "Her SSN-style tax ID is {GOV_ID}, keep it safe.",
    "Reminder: {PERSON} said to text {PHONE} once the build is green.",
    "Forward the meeting notes to {EMAIL} and cc {PERSON}.",
    "Landlord wants the lease mailed to {ADDRESS} by the 5th.",
    "ID on the form: {GOV_ID}.",
    "Dinner at {PERSON}'s place, {ADDRESS}, at 7.",
    "If the recruiter calls from {PHONE} pick up, it's about the co-op.",
    "Use {EMAIL} for the Canvas login recovery.",
    "{PERSON} needs my document number {GOV_ID} for the visa letter.",
    "Draft a thank-you note to {PERSON} for the referral.",
    "Emergency contact: {PERSON}, {PHONE}.",
    "Update my billing address to {ADDRESS}.",
    "The bank asked me to confirm {GOV_ID} over the phone.",
    "Reply to {EMAIL} saying the demo moved to Thursday.",
    "{PERSON} lives at {ADDRESS} now.",
    "WhatsApp {PHONE} the hotel booking screenshot.",
    "Add {PERSON} ({EMAIL}) to the project repo.",
    "Pan card / ID for the rental: {GOV_ID}.",
    "Pick up the parcel for {PERSON} from {ADDRESS}.",
    "Note from the call with {PERSON}: follow up at {EMAIL}.",
]

CLEAN = [
    "Finish the NLP homework before the Friday deadline.",
    "The retrieval eval should run after every chunking change.",
    "Buy oat milk, eggs and coffee filters on the way home.",
    "Gym tomorrow morning, legs and core.",
    "Read the attention paper again and write a one-page summary.",
    "The co-op fair is in the student center next week.",
    "Refactor the router so cloud calls fail loudly instead of silently.",
    "Book a quiet study room for the group project.",
    "Remember to water the plants before leaving for the weekend.",
    "Try the new ramen place near campus with the study group.",
    "Ask the professor whether the final project can be done in pairs.",
    "Switch the default model to the smaller one to save memory.",
    "The demo went well, but the latency on the first query was high.",
    "Clean up the old branches in the repository.",
    "Laundry on Sunday, groceries on Monday.",
    "Write tests for the session handover before merging.",
    "Look into why the cockpit page flickers on reload.",
    "Prepare slides for the reading group on retrieval augmented generation.",
    "Call home this weekend.",
    "Start the resume rewrite with the strongest project first.",
    "The weather in Boston is going to be cold all week.",
    "Renew the library books online before they are overdue.",
    "Practice two medium problems on arrays before the interview.",
    "Set up a reminder for the dentist next month.",
    "Compare the local model answers with the cloud answers side by side.",
    "Make dal and rice for dinner, enough for leftovers.",
    "The hackathon team wants to meet in the library after class.",
    "Back up the notes folder to the external drive.",
    "Move the privacy audit log to a rotating file.",
    "Watch the lecture recording on transformers before the quiz.",
    "Cancel the free trial before it renews.",
    "The router picked the local model for every short question today.",
    "Ask the TA about the grading rubric for the midterm.",
    "Sleep earlier this week, the mornings have been rough.",
    "Draft the cover letter for the robotics internship.",
    "Fix the flaky test in the scout module.",
    "Plan a weekend trip with friends once exams are over.",
    "Order a new charger for the laptop.",
    "The coffee machine in the lab is broken again.",
    "Summarize the backlog into three priorities for next cycle.",
    "Check whether the embeddings need a full reindex after the model change.",
    "Write a short blog post about local-first assistants.",
    "Pay attention to the warm-up steps when fine-tuning.",
    "The study group moved to the second floor.",
    "Practice the elevator pitch out loud before the career fair.",
    "Update the README with the new install steps.",
    "Organize the photos from the trip into albums.",
    "Run the linter before pushing.",
    "Read two chapters of the novel tonight.",
    "Ask for feedback on the poster draft.",
    "Learn how the reranker changes the ordering of results.",
    "Take a walk after lunch instead of scrolling.",
    "Collect the lab notebook from the shared shelf.",
    "Rewrite the onboarding doc so a new contributor can follow it.",
    "Meal prep for the week on Sunday afternoon.",
    "Try the dark theme for the cockpit and see if it is easier to read.",
    "Ask the career office to review the resume.",
    "Turn off notifications during deep work blocks.",
    "Review the pull request from the hackathon team.",
    "Book flights for winter break early this year.",
]

# Realistic text with numbers and codes that are NOT personal data.
NEAR_MISS_T = [
    "Upgrade Python to 3.{a}.{b} and pin numpy to 1.{c}.{d}.",
    "Order #{n6} shipped, should arrive in {s} days.",
    "Commit {hex10} fixed the flaky timeout test.",
    "The jacket costs ${p}.99 after the discount.",
    "Lecture for AAI{c4} moved to room {r3}.",
    "Final loss {f1}, validation accuracy {f2} after {s} epochs.",
    "Set the learning rate to 0.000{s} and batch size to {pow2}.",
    "The server listens on port {port} and the metrics on {port2}.",
    "Meeting on 2026-0{m}-1{s} at 1{s}:30 in the main hall.",
    "The dataset has {big} rows and {s}{s} columns.",
    "Flight UA {fl} departs at 7:{mm} AM from gate B{s}.",
    "ISBN 978-0-{n5}-{n3}-{s} is the edition the course uses.",
    "Error code 0x{hex6} came back from the driver again.",
    "Ticket KAGE-{n3} tracks the gate refactor.",
    "Version {s}.{c}.{d}.{a} of the app broke the widget.",
    "Trained for {big} steps on {s} GPUs with seed {n5}.",
    "The model is {s}B parameters and needs {pow2} GB of memory.",
    "Invoice total came to ${n3},{n3}.00 for the cluster.",
    "Build {n8} passed all {n3} tests in {s} minutes.",
    "PR #{n4} adds the streaming endpoint.",
    "Grade breakdown: midterm {s}0 percent, project {s}0 percent.",
    "Tracking number 1Z{alnum16} shows it is out for delivery.",
    "The GPU temperature peaked at {s}{s} degrees during training.",
    "Room {r3} in building {s}, floor {s}.",
    "The sprint runs from 2026-1{s0}-0{s} to 2026-1{s0}-2{s}.",
    "Cache hit rate {f1}, p95 latency {n3} ms.",
    "Model checkpoint step_{big}.pt is the best so far.",
    "Unix timestamp {ts} is when the job finished.",
    "Coordinates in the embedding plot: x {f1}, y {f2}.",
    "Course CS{c4} meets Tuesdays and Thursdays.",
]


def fill_near(t: str) -> str:
    v = {
        "a": rng.randint(0, 13), "b": rng.randint(0, 9), "c": rng.randint(1, 26), "d": rng.randint(0, 9),
        "n3": rng.randint(100, 999), "n4": rng.randint(1000, 9999), "n5": rng.randint(10000, 99999),
        "n6": rng.randint(100000, 999999), "n8": rng.randint(10000000, 99999999),
        "s": rng.randint(1, 9), "s0": rng.randint(0, 2), "p": rng.randint(19, 249),
        "hex10": "".join(rng.choice("0123456789abcdef") for _ in range(10)),
        "hex6": "".join(rng.choice("0123456789ABCDEF") for _ in range(6)),
        "c4": rng.choice([5100, 5200, 6120, 6620, 7150, 6105]),
        "r3": rng.randint(100, 499), "f1": f"0.{rng.randint(1000, 9999)}", "f2": f"0.{rng.randint(1000, 9999)}",
        "pow2": rng.choice([16, 32, 64, 128, 256]), "port": rng.choice([8080, 8000, 5173, 3000, 11434]),
        "port2": rng.choice([9090, 9100, 4317]), "m": rng.randint(1, 9),
        "big": rng.randint(100000, 2000000), "fl": rng.randint(100, 2999), "mm": f"{rng.randint(0, 59):02d}",
        "alnum16": "".join(rng.choice("0123456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(16)),
        "ts": rng.randint(1700000000, 1790000000),
    }
    return t.format(**v)


def fill_template(t: str) -> tuple[str, list[dict]]:
    out, ents, i = "", [], 0
    while i < len(t):
        if t[i] == "{":
            j = t.index("}", i)
            typ = t[i + 1:j]
            val, fmt = GEN[typ]()
            ents.append({"start": len(out), "end": len(out) + len(val), "type": typ, "value": val, "fmt": fmt})
            out += val
            i = j + 1
        else:
            out += t[i]
            i += 1
    return out, ents


def main(out_dir: Path) -> None:
    recs = []
    n = 0
    for k in range(240):
        text, ents = fill_template(TEMPLATES[k % len(TEMPLATES)])
        recs.append({"id": f"p{k:03d}", "group": "pii", "text": text, "entities": ents})
        n += len(ents)
    for k, s in enumerate(CLEAN):
        recs.append({"id": f"c{k:03d}", "group": "clean", "text": s, "entities": []})
    for k in range(90):
        recs.append({"id": f"n{k:03d}", "group": "near_miss", "text": fill_near(NEAR_MISS_T[k % len(NEAR_MISS_T)]), "entities": []})
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "gate_set.jsonl", "w") as f:
        for r in recs:
            assert all(r["text"][e["start"]:e["end"]] == e["value"] for e in r["entities"])
            f.write(json.dumps(r) + "\n")
    from collections import Counter
    c = Counter(e["type"] for r in recs for e in r["entities"])
    print(f"{len(recs)} sentences, {n} entities: {dict(c)}; clean={len(CLEAN)} near_miss=90")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "data"))
