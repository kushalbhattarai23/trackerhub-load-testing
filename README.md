# TrackerHub load tests

Load tests I wrote with **Apache JMeter** for my own app, **TrackerHub** (a React app with a Supabase backend for
finance, movies and TV tracking). The goal: find out what happens when many people sign up and use the app at once.

> Results are from runs on **23 September 2026**. Full write-up: [docs/findings.md](docs/findings.md).

## What the tests found

| | 10-flow baseline | Ramp to about 300 accounts (22 min) | Ramp of 500 users over 10 min |
|---|---|---|---|
| User flows started | 10 | 685 | 500 |
| Flows that got past login | 10 (100%) | 425 (62%) | 191 (38%) |
| Sign-up/login calls refused with HTTP 429 | 0% | 34% | 53% |

- **Sign-up and login hit Supabase's rate limit. That was a mistake in my test, not a weakness in TrackerHub.**
  840 of 1,994 sign-up/login calls (42%) were refused with `429 Too Many Requests`. Supabase limits sign-ups and
  sign-ins per IP address (by default 30 sign-ups and 150 token requests per 5 minutes), and all my virtual users
  came from one computer, so they shared one address. At the peak the test sent 247 sign-ups and 300 logins in
  5 minutes. So the test measured that limit, and fewer users reached the app as the load rose.
- **For the users who did get in, the app held up.** Every logged-in user's wallet and finance transaction was
  created (626 of 626), and there were **no 5xx responses in the whole run**. Because the limit let so few users
  through, the data side saw less load than the plan intended, so this is a weaker result than it sounds.
- **Access control worked.** All 2,845 requests sent without a valid login were refused with `401`.
- **My test had other flaws** (see "Known gaps"): no stop on failure, no response times, shared accounts, and one
  show tracked by everyone.

## What is in this repo

| Path | What it is |
|---|---|
| `jmeter/trackerhub_user_flow.jmx` | One user's whole journey, 1 thread. A smoke test to check the flow before scaling up. |
| `jmeter/trackerhub_staged_load.jmx` | The staged load test: 9 stages from 10 to 1,000 virtual users. **Only Stage 1 (10 users) is switched on.** |
| `jmeter/users.example.csv` | Shape of the user list the staged plan reads. Make the real one with the script below. |
| `scripts/generate_users.py` | Creates `jmeter/users.csv` with throwaway test accounts. |
| `scripts/analyze_results.py` | Turns the `data.csv` a run writes into summary tables. |
| `results/2026-09-23-summary.md` | The summary of the real runs, produced by that script. |
| `docs/findings.md` | What I found, what it means, and what I would do next. |

The user journey (12 requests per user): sign up or log in, create a wallet, add a finance transaction, add a movie,
mark it watched, add it to the watchlist, start tracking a TV show, then mark an episode watched and not watched.

## How to run it

1. Install [Apache JMeter](https://jmeter.apache.org/) 5.6 or newer (it needs Java 8 or newer).
2. Make the test accounts: `python scripts/generate_users.py 1000` (writes `jmeter/users.csv`).
3. Run Stage 1 without the GUI. You need a Supabase project address and its **anon (public) key**:

   ```bash
   jmeter -n -t jmeter/trackerhub_staged_load.jmx \
     -Jsupabase_host=YOUR-PROJECT-REF.supabase.co \
     -Jsupabase_anon_key=YOUR_ANON_KEY
   ```

4. Look at the result: `python scripts/analyze_results.py jmeter/data.csv`.
5. For a bigger stage, open the plan in the JMeter GUI, disable Stage 1, enable **one** larger stage, and run again.
   Go up one step at a time and stop when failures begin.

## Please read before you run it

- **Only test a backend you own.** The plans create real accounts and rows in the database, every time they run.
  Use a separate test project when you can, and delete the test data afterwards.
- **Supabase limits how fast accounts can be created.** The higher stages hit that limit (the main finding above),
  so they measure the limit as much as your app. Check the project's Auth rate-limit settings first.
- Keep `users.csv`, `data.csv` and the anon key out of git. The `.gitignore` already covers the two files.

## Known gaps (and what I would change next time)

- **One IP address for all users.** This caused the 429s. Next: run a separate test project with the Auth rate
  limits raised, or spread the load over several machines, or log in once and reuse the access tokens so the load
  goes to the data endpoints and not to sign-in.
- **Account creation inside the load.** Sign-up is the most limited endpoint and real users do not create hundreds of
  accounts in minutes. Next: create the accounts once, before the test.
- **Response times** (average, 95th percentile) and throughput were not recorded. Next: save a JMeter results file
  (`-l results.jtl`) and an HTML report on every run.
- **No pass/fail checks** (assertions) in the plans, and **no stop-on-failure**, so a failed login was followed by
  data requests that could only return `401`.
- **Accounts were shared.** The baseline run used one account for 10 flows, and the long run reused about 300 accounts
  for 685 flows (up to 7 flows per account).
- **Everyone tracked the same TV show**, which produced the 404 `409 Conflict` responses. That is test data, not a
  finding.
- **Stages 8 and 9 (750 and 1,000 users) were never run**; the largest run in the log is the 500-user stage.
- **No server-side numbers** (database load, Supabase dashboard). Next: capture them alongside each run.
