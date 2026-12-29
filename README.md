# Dealer inventory report

Every week this reads the new and used inventory straight from 25 dealers' own websites
(8 Toyota, 9 Chevrolet, 7 Buick GMC, plus Avis Ford) and writes one Excel workbook:

| Sheet | What it shows |
|---|---|
| Matick Ordering | Ordering call for Matick Toyota, Chevrolet and Buick GMC by model line, market trends, and big week-over-week moves at other dealers (details below). |
| Toyota / Chevrolet / Buick GMC Summary | New units by model per dealer, used count, new in stock now. Under each dealer, the change since the previous run (green up, red down, yellow flat). |
| Run Log | Which dealers were read, how many vehicles, and why any failed. |
| One tab per dealer | Every vehicle on that store's site. |
| All Vehicles | All dealers in one list. |

The layout and counting rules match the December 10, 2026 workbook. Rebuilding that workbook's
data with this code gives the same summary numbers, except for three columns the websites don't
support (see "Known gaps").

## Matick ordering summary

Dealer sites show inventory, not sales. So the report treats a VIN that was on a dealer's site
last week and is gone this week as **left stock**. That's almost always a sale, but it can also
be a dealer trade or a wholesale unit. Each week's vehicle list is saved in `history/vehicles/`
so the next run can tell what left.

For each Matick model line the sheet shows:

* new units on hand, on the lot, and in transit/at the factory, plus units on the lot more than 90 days
* units that left stock, Matick's days supply, and the market's (the other same-brand dealers in this report)
* Matick's share of the group's inventory vs. its share of units that left stock
* **Action**: *Order more* (with a suggested unit count to reach the market's days supply, held between 30 and 75 days), *Maintain*, or *Hold / reduce* (more than 1.5× the target days supply). If fewer than 3 Matick units left stock, Matick's rate is blended with the market's, and the row says so.

Below that come the fastest- and slowest-moving lines at other dealers, and any dealer/line that
moved at least ±5 units and ±20% since the last run. Moves that match the trend are listed first,
such as a drawdown on a fast-moving line.

Limits worth knowing:

* The first live run only shows inventory. Sell rates start with the second weekly run (the
  December 10 workbook is saved as week zero, so a run in mid-December already has one comparison).
* One week of data is noisy. Weigh the suggestions more heavily once a month of history has built up.
* Seasonality needs a year of history. Until then the seasonal line is a general Michigan-dealer
  pattern, labelled as such, and isn't measured from this data.
* The suggested order is a starting point. It doesn't know allocation, incentives or factory constraints.

## How each site is read

Dealer sites run on four platforms, and each one has its own reader in `inventory/platforms/`.
All four drive a real browser (Microsoft Edge on Windows), load the dealer's inventory page,
and read the same data that page shows a visitor.

| Platform | Dealers | How |
|---|---|---|
| DealerOn | Matick (all 3), Moran (both), Serra (all 3), Les Stanford, Feldman (both), LaFontaine (both), Causley, Avis Ford | The search page's own vehicle JSON, 96 per page |
| Dealer.com | Fox (both), Golling, Suburban (both), Szott, Lunghamer | The listing page's own inventory JSON |
| Team Velocity | Page Toyota | The site's vehicle sitemap, then the detail-page data for each vehicle |
| Dealer Inspire | Victory Toyota, Bowman Chevrolet | The result cards on each listing page |

Dealers and their settings live in `dealers.yaml`. To add a dealer, copy a line from a dealer
on the same platform and change the name, label, site and store.

## Running it

**Weekly, automatically, on GitHub.** `.github/workflows/weekly.yml` runs every Sunday at
11:00 UTC (6:00 AM Eastern in winter, 7:00 AM in summer). GitHub can start scheduled runs
late when it is busy (one started 9 hours late), so the email may arrive later than 6 AM. It reads every dealer, sends the email,
keeps the workbook for 90 days under the run's **Artifacts** (Actions tab → the run → Artifacts),
and commits that week's history to `history/`. You can also start it any time with **Actions →
Weekly dealer inventory report → Run workflow**. GitHub only runs the schedule once this is on
the `main` branch.

On December 14, 2026, a run from GitHub's servers read all five platforms, Bowman and Victory
behind Cloudflare included. If a site starts blocking GitHub later, that dealer shows **FAILED**,
never zero. The next run then compares against that dealer's last good run. The fallback is to
run it on a Windows PC:

```powershell
git clone https://github.com/rwilli249/dealer-inventory-report
cd dealer-inventory-report
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
.\.venv\Scripts\python.exe run_report.py --channel msedge --only "Fox Toyota"   # quick test
powershell -ExecutionPolicy Bypass -File scripts\install_task.ps1               # every Sunday 6 AM
```

## Email

The report is sent from a Gmail account over SMTP, using a Google **app password** (a
16-character password for this one use, which you can revoke any time). Add these repository
secrets (Settings → Secrets and variables → Actions → New repository secret):

| Secret | Value |
|---|---|
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_USER` | the Gmail address |
| `SMTP_PASSWORD` | the app password (myaccount.google.com/apppasswords; needs 2-Step Verification) |
| `SMTP_FROM` | the Gmail address |

**Dealers that block GitHub (Bowman, Victory).** Their sites often keep GitHub's servers on a
Cloudflare check page. The Windows PC reads just the `pc_dealers` listed in `dealers.yaml` every
Sunday at 5:00 AM and pushes the result to `pc-readings/`. When the GitHub run can't read one of
those dealers itself, it uses a PC reading up to 2 days old, and the Run Log says so. One-time setup
on the PC, after `scripts\setup.ps1`:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_pc_reading.ps1          # test now
powershell -ExecutionPolicy Bypass -File scripts\install_pc_reading_task.ps1 # every Sunday 5 AM
```

The PC has to be on or asleep (the task wakes it), signed in, and able to `git push` to this repo.

Then send one test: **Actions → Weekly dealer inventory report → Run workflow**, and put one
address in *test_recipient*. Once the test looks right, set `email.enabled: true` in
`dealers.yaml` and the Sunday run emails everyone under `email.recipients`.

Outlook / Microsoft 365 isn't used, because Microsoft has turned off password-based SMTP sign-in
for most accounts. Sending from a company Microsoft 365 mailbox would need an app registration
approved by its IT admin.

## Known gaps

* **Page Toyota** doesn't show in-stock vs in-transit, so its "New In Stock Now" is blank.
* **Bowman Chevrolet** (Dealer Inspire) doesn't list engines or lot status on its result cards,
  so its Silverado 2.7 / 5.3 / 6.2 columns and "New In Stock Now" are blank. The December workbook took those from the site's
  filter by hand.
* Group websites (Feldman, LaFontaine, Matick, Victory) list sister stores' cars. Each dealer's
  `store` setting decides which units count. If no unit matches, the Run Log says so.

## Development

```bash
pip install -r requirements.txt
python -m pytest -q
python run_report.py --from-workbook "Dealer Inventory File.xlsx" --date 2026-12-10 --no-history
```
