# Findings: load testing TrackerHub

Runs on **23 September 2026** against the TrackerHub Supabase backend, using the plans in `../jmeter/`.
The raw numbers are in [`../results/2026-09-23-summary.md`](../results/2026-09-23-summary.md); regenerate them
with `scripts/analyze_results.py`.

## What I set out to answer

If a lot of people sign up and use TrackerHub at the same time, where does it start to fail, and how?

## How I tested

- **One user journey, 12 requests:** sign up or log in, create a wallet, add a finance transaction, add a movie, mark
  it watched, add it to the watchlist, track a TV show, mark an episode watched, then not watched.
- **Each virtual user had its own account**, read from a list of 1,000 prepared test accounts. The plan logs in first
  and only signs up when the login fails, so accounts made in earlier runs were reused.
- **Staged load:** nine stages defined, from 10 up to 1,000 virtual users, run one at a time with a ramp-up
  (for example 500 users over 10 minutes). The log shows three runs: a small baseline, a long ramp of about
  300 accounts (685 user flows, 22 minutes), and a 500-user ramp.
- **What was recorded:** every step appended a line to `data.csv` with the time, the step, and the HTTP status code.

## Results

| | Baseline | Ramp, about 300 accounts | 500-user ramp |
|---|---|---|---|
| Duration | 1 min | 22 min | 10 min |
| User flows started | 10 | 685 | 500 |
| Flows that got past login | 10 (100%) | 425 (62%) | 191 (38%) |
| Sign-up/login calls | 19 | 1,110 | 865 |
| Refused with `429` | 0 (0%) | 379 (34%) | 461 (53%) |

Across the three runs: **9,847 logged steps** (every sign-up, login and data-changing request; read-only lookups are not logged), **no server errors (5xx)**, and 840 `429` responses, every one of
them on sign-up or login.

## What went well

1. **The data side held up under this load.** Of the 626 flows that got logged in, all 626 created a wallet and a
   finance transaction. The movie steps succeeded for 622 of them; the other 4 hit a duplicate-movie edge case
   (see below). No data step returned a server error at any stage.
2. **Access control behaved correctly.** In 569 flows the login failed, but the script carried on anyway. All
   2,845 of those requests (5 steps each) were refused with `401`, and none got through without a valid login.
3. **Duplicates were rejected cleanly.** Tracking the same show twice returned `409 Conflict` (404 times), which
   is the right answer, not an error or a duplicate row.

## The main lesson: my test hit Supabase's rate limit

**The 429s were Supabase's per-IP Auth rate limit, and the cause was my test setup, not TrackerHub.**

- Supabase limits sign-ups and sign-ins per IP address. The defaults are 30 requests per 5 minutes for sign-up and
  150 per 5 minutes for the token (login) endpoint
  ([Supabase docs](https://supabase.com/docs/guides/auth/rate-limits)). The limits can be changed per project.
- All virtual users ran on one computer, so they shared a single IP address.
- At the busiest point the log shows **247 sign-ups and 300 logins within 5 minutes**, about eight times and twice
  those defaults. Sign-up had the most 429s (527 of 800, 66%) and login fewer (313 of 1,194, 26%), which fits.

What this means for the results:

- The test was measuring the Auth limit, not how TrackerHub copes. At 500 users only 38% of flows got past login.
- The data side received less load than the plan intended, so "no 5xx and 626 of 626 wallets created" is a weaker
  result than it looks. It holds for the load that got through, not for 500 simultaneous users.
- I have **no evidence of a weakness in TrackerHub itself**. The only thing I saw about the app is how it behaved for
  users who were let in.

## Other mistakes in my test

| # | Mistake | Effect | Next time |
|---|---|---|---|
| 1 | One IP address for all users | The per-IP limit hid the real load (above) | Test project with raised limits, or several machines, or log in once and reuse tokens |
| 2 | Sign-up inside the load | Sign-up is the most limited endpoint, and real users do not create hundreds of accounts in minutes | Create the accounts once, before the test |
| 3 | No stop on failure | After a failed login the five data steps still ran, giving 2,845 pointless `401`s | Skip a user's remaining steps when login fails |
| 4 | No pass/fail checks | Failures were only visible by reading status codes afterwards | Assert on the status code and the access token |
| 5 | No response times recorded | **The test cannot say how fast the app was.** I do not claim any latency or throughput | Save a results file and the HTML report every run |
| 6 | Shared accounts | The baseline used one account for 10 flows; the long run reused about 300 accounts for 685 flows (up to 7 each) | One account per virtual user |
| 7 | Everyone tracked the same TV show | 404 `409 Conflict` responses, which are test data, not a finding | Give each user different data |
| 8 | Test accounts left in the database | 800 sign-ups were attempted against the real project | Use a test project, and delete the `jmeter_test_` accounts afterwards |
| 9 | Single run per stage, largest run 500 users | The numbers are indicative, not statistical; stages 8 and 9 never ran | Repeat each stage and keep the raw results |

## What I would do next

1. Run on a separate Supabase project (or raise its Auth rate limits), so the test reaches the data side.
2. Create the accounts once, then load only the data endpoints with reused access tokens.
3. Add response-time and throughput recording (`-l results.jtl`, JMeter's HTML report), plus assertions and stop-on-failure.
4. Capture Supabase's own dashboard numbers (database load, auth requests) during each run.
5. Re-run the 300- and 500-user stages and compare.
