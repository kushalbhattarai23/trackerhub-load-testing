#!/usr/bin/env python3
"""Create users.csv for the staged plan: one throwaway test account per virtual user.

    python scripts/generate_users.py            # 1000 accounts -> jmeter/users.csv
    python scripts/generate_users.py 250 out.csv

The accounts use the reserved domain example.com, so nobody real receives mail. The plan logs in first and
only signs up when the login fails, so the accounts are created on the first run and reused after that.
The password is random on every run and is only stored in users.csv (which is git-ignored).
"""
import csv
import secrets
import string
import sys
import time

count = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
out = sys.argv[2] if len(sys.argv) > 2 else "jmeter/users.csv"
stamp = int(time.time() * 1000)
alphabet = string.ascii_letters + string.digits
password = "".join(secrets.choice(alphabet) for _ in range(12))

with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["email", "password"])
    for i in range(1, count + 1):
        w.writerow([f"jmeter_test_{stamp}_{i}@example.com", password])
print(f"wrote {count} accounts to {out}")
