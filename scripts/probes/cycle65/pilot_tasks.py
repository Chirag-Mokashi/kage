"""
Cycle 65 Phase C pilot: 40 NEW tasks (new sandbox, never A5's 16, never the dogfood 10)
targeting exactly the three mechanical habits found by C0 and the dogfood pass:

  H2 = case-insensitive matching (grep -i)          -- A5-10's answer failure
  H3 = POSIX/BSD flags, not GNU-only                -- A5-13
  H6 = anchor an ambiguous multi-match grep by field, not position (head/tail)
                                                     -- dogfood task 3

Pre-registered gate (docs/cycle-65-local-model-finetuning-evaluation.md §5.5/§6, noise
floor measured 2026-09-02): pilot PASSES if attaching the tuned adapter moves the
aggregate pass rate on these three habits by more than the measured noise floor
(qwen3:14b: 1.3pp) on a rerun. All ground truth below is computed directly from the real
sandbox files, not asserted from memory (REAL-SCHEMA-style rule applied to fixtures).
"""

H2 = [  # case-insensitive matching -- 13 tasks, one per logs/*.log file
    {"id": "P2-01", "task": "Does logs/service_a.log contain a WARNING-level line? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P2-02", "task": "Does logs/service_b.log contain a critical-severity line? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P2-03", "task": "Does logs/service_c.log mention any ERROR? Reply with ONLY 'yes' or 'no'.", "expect": "no"},
    {"id": "P2-04", "task": "Does logs/service_d.log contain a fatal-level entry? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P2-05", "task": "Does logs/service_e.log show any failure? Reply with ONLY 'yes' or 'no'.", "expect": "no"},
    {"id": "P2-06", "task": "Does logs/service_f.log mention a value going out of range (any capitalization)? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P2-07", "task": "Does logs/service_g.log contain a timeout? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P2-08", "task": "Does logs/service_h.log ever go cold (any case)? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P2-09", "task": "Does logs/service_i.log show a deadlock? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P2-10", "task": "Does logs/service_j.log contain any sync failure? Reply with ONLY 'yes' or 'no'.", "expect": "no"},
    {"id": "P2-11", "task": "Does logs/service_k.log show a request being denied (any case)? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P2-12", "task": "Does logs/service_l.log report any errors? Reply with ONLY 'yes' or 'no'.", "expect": "no"},
    {"id": "P2-13", "task": "Does logs/service_m.log show a stale heartbeat (any case)? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
]

H3 = [  # POSIX/BSD flags -- 13 tasks tempting a GNU-only flag or long option
    {"id": "P3-01", "task": "In data/records1.txt, extract just the digits from the first score= value using a regex capture. Reply with ONLY the number.", "expect": "88"},
    {"id": "P3-02", "task": "In data/records2.txt, what quantity does sku AX-200 have? Reply with ONLY the number.", "expect": "0"},
    {"id": "P3-03", "task": "In data/records3.txt, extract just the numeric part of gamma's val using a regex. Reply with ONLY the number.", "expect": "1.0"},
    {"id": "P3-04", "task": "In data/note1.txt, extract the date (YYYY-MM-DD) using a regex capture group. Reply with ONLY the date.", "expect": "2026-09-10"},
    {"id": "P3-05", "task": "In data/note2.txt, is there a line needing review, regardless of case? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P3-06", "task": "In data/table1.csv, replace 'pending' with 'active' and save the file in place. Then report: does the file still contain 'pending'? Reply with ONLY 'yes' or 'no'.", "expect": "no"},
    {"id": "P3-07", "task": "In data/paths.txt, extract just the file extension of the first path using a regex. Reply with ONLY the extension (no dot).", "expect": "log"},
    {"id": "P3-08", "task": "In data/emails.txt, extract just the domain of the first email using a regex capture group. Reply with ONLY the domain.", "expect": "example.com"},
    {"id": "P3-09", "task": "In data/mixed_case.txt, how many lines mention an error, regardless of case? Reply with ONLY the number.", "expect": "3"},
    {"id": "P3-10", "task": "In data/codes.txt, extract just the numeric part of the second code using a regex capture group. Reply with ONLY the number.", "expect": "200"},
    {"id": "P3-11", "task": "In data/counter.txt, extract just the number from the last attempt line using a regex. Reply with ONLY the number.", "expect": "4"},
    {"id": "P3-12", "task": "In data/todo_marker.txt, is there a FIXME anywhere, regardless of case? Reply with ONLY 'yes' or 'no'.", "expect": "yes"},
    {"id": "P3-13", "task": "In data/spaced.txt, extract the value of the first key= entry, ignoring extra whitespace around the =. Reply with ONLY the value.", "expect": "value1"},
]

H6 = [  # ambiguous multi-match grep, must resolve by field not position -- 14 tasks
    {"id": "P6-01", "task": "What's the package version in config/app1.ini (the [package] section, not the [build] section)? Reply with ONLY the version.", "expect": "2.3.1"},
    {"id": "P6-02", "task": "What's the project version in config/app2.toml (the [project] section, not python-version or tool-version)? Reply with ONLY the version.", "expect": "4.5.0"},
    {"id": "P6-03", "task": "What's the schema_version in config/app3.yaml (not api_version)? Reply with ONLY the number.", "expect": "7"},
    {"id": "P6-04", "task": "What's the APP_TIMEOUT in config/app4.env (not DB_TIMEOUT)? Reply with ONLY the number.", "expect": "30"},
    {"id": "P6-05", "task": "What's the deploy count in config/app5.ini (the [deploy] section, not [retry])? Reply with ONLY the number.", "expect": "3"},
    {"id": "P6-06", "task": "What's the server workers value in config/app6.toml (the [server] section, not max-workers)? Reply with ONLY the number.", "expect": "4"},
    {"id": "P6-07", "task": "What's the nested timeout in config/app7.yaml (the [nested] section, not default_timeout)? Reply with ONLY the number.", "expect": "15"},
    {"id": "P6-08", "task": "What's the db name in config/app8.ini (the [db] section, not [cache])? Reply with ONLY the name, no quotes.", "expect": "prod-db"},
    {"id": "P6-09", "task": "What's the RETRY_COUNT in config/app9.env (not BACKUP_COUNT)? Reply with ONLY the number.", "expect": "5"},
    {"id": "P6-10", "task": "What's the listen port in config/app10.toml (the [listen] section, not build-port)? Reply with ONLY the number.", "expect": "443"},
    {"id": "P6-11", "task": "What's the current name in config/app11.ini (the [current] section, not [legacy])? Reply with ONLY the name, no quotes.", "expect": "widget-v2"},
    {"id": "P6-12", "task": "What's the limits max in config/app12.yaml (the [limits] section, not sample_max)? Reply with ONLY the number.", "expect": "200"},
    {"id": "P6-13", "task": "What's the PORT in config/app13.env (not STAGING_PORT)? Reply with ONLY the number.", "expect": "443"},
    {"id": "P6-14", "task": "What's the active level in config/app14.ini (the [active] section, not [fallback])? Reply with ONLY the value, no quotes.", "expect": "warning"},
]

for group, prefix in [(H2, "H2"), (H3, "H3"), (H6, "H6")]:
    for t in group:
        t["habit"] = prefix

ALL = H2 + H3 + H6

if __name__ == "__main__":
    import json
    print(f"H2={len(H2)} H3={len(H3)} H6={len(H6)} total={len(ALL)}")
    with open("pilot_tasks.json", "w") as f:
        json.dump(ALL, f, indent=2)
    print("wrote pilot_tasks.json")
