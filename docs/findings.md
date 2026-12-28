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

## Issues found

| # | Issue | Evidence | Why it matters | Suggested fix |
|---|---|---|---|---|
| 1 | **Sign-up and login get throttled as load rises** | 42% of 1,994 sign-up/login calls refused with `429`; 34% at about 300 accounts, 53% at 500 users | A burst of new users (a launch, a link going viral) would see many sign-ups fail, and the app would look broken. | Check the project's Auth rate limits. Retry with a short, growing delay. Tell the user "too many people right now, try again in a minute". |
| 2 | **A throttled sign-up leads to a confusing login error** | 477 logins answered `400`; most likely accounts that did not exist because their sign-up had been refused | The user sees "invalid credentials" when the real cause is "we were busy". | Show a specific message for `429`, and do not send a login for an account whose sign-up failed. |
| 3 | **A duplicate movie leads to errors in the next steps** | 4 flows got `409` on add-movie, then `400` on mark-watched and on watchlist | Small (4 of 626), but the chain of failures could surprise a user. | Make add-movie idempotent, or return the existing movie. |

I did not open the Supabase dashboard during these runs, so the cause of issue 1 is an interpretation: `429` on the
authentication endpoints is what a rate limit looks like, and it only appears on those endpoints.

## Problems in my own test

- **No stop on failure.** After a failed login, the plan still fired the five data steps. That inflated the
  `401` count to 2,845 and made the failure rate look more dramatic than the user experience is.
- **No pass/fail checks (assertions).** Failures were only visible by reading the status codes afterwards.
- **No response times.** `data.csv` holds status codes, not durations. So **this test cannot say how fast the app
  was**, only which requests were accepted or refused. I do not claim any latency or throughput figure.
- **Largest run: 500 users.** Stages 8 and 9 (750 and 1,000 users) were never run.
- **One shared password** for all test accounts, and a single run per stage, so the numbers are indicative, not
  statistical.

## What I would do next

1. Add response-time and throughput recording (`-l results.jtl`, JMeter's HTML report) to every run.
2. Add assertions and stop a user's flow as soon as login fails.
3. Re-run the 300- and 500-user stages after the Auth rate limits are reviewed, to see how far the success rate moves.
4. Capture Supabase's own dashboard numbers (database load, auth requests) during each run.
5. Run against a separate test project, and clean up the generated accounts and rows after each run.
