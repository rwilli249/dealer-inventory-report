# Dealer inventory report

Every week this reads the new and used inventory straight from 25 dealers' own websites
(8 Toyota, 9 Chevrolet, 7 Buick GMC, plus Avis Ford) and writes one Excel workbook:

| Sheet | What it shows |
|---|---|
| Toyota / Chevrolet / Buick GMC Summary | New units by model per dealer, used count, new in stock now. Under each dealer, the change since the previous run (green up, red down, yellow flat). |
| Run Log | Which dealers were read, how many vehicles, and why any failed. |
| One tab per dealer | Every vehicle on that store's site. |
| All Vehicles | All dealers in one list. |

The layout and counting rules match the December 10, 2026 workbook. Rebuilding that workbook's
data with this code gives the same summary numbers, except for three columns the websites don't
support (see "Known gaps").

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

One-time setup on the Windows PC that will run it (needs Python 3.10+):

```powershell
git clone https://github.com/rwilli249/dealer-inventory-report
cd dealer-inventory-report
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
.\.venv\Scripts\python.exe run_report.py --channel msedge --only "Fox Toyota"   # quick test
```

Schedule it for every Monday at 7:00 AM:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_task.ps1
```

The workbook lands in `reports\Dealer Inventory Report YYYY-MM-DD.xlsx`. Each run's counts are
saved in `history/counts/` and pushed to GitHub, so next week's change rows have something to
compare against. The first run compares against the December 10 workbook.

### Why a PC and not GitHub Actions

Bowman Chevrolet and Victory Toyota sit behind Cloudflare. In a normal browser on a home or
office connection the check clears by itself in a few seconds. From cloud servers it often
does not, and the code never tries to get around a block. The `cloud-probe` job in
`.github/workflows/ci.yml` tests one dealer per platform from GitHub's servers on every pull
request. If it shows every platform getting through, the weekly run can move to a GitHub
Actions schedule.

A dealer that can't be read shows **FAILED** on the summary, never zero, and its change row is
skipped. The next run compares against that dealer's last good run.

## Email

The weekly run can email the workbook to a distribution list. It is **off** until you turn it
on in `dealers.yaml`:

```yaml
email:
  enabled: true
  recipients: [someone@example.com]
```

and set the mail server on the PC as environment variables: `SMTP_HOST`, `SMTP_PORT`
(default 587), `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`.

## Known gaps

* **Page Toyota** doesn't show in-stock vs in-transit, so its "New In Stock Now" is blank.
* **Bowman Chevrolet** (Dealer Inspire) doesn't list engines on its result cards, so its
  Silverado 2.7 / 5.3 / 6.2 columns are blank. The December workbook took those from the site's
  filter by hand.
* Group websites (Feldman, LaFontaine, Matick, Victory) list sister stores' cars. Each dealer's
  `store` setting decides which units count. If no unit matches, the Run Log says so.

## Development

```bash
pip install -r requirements.txt
python -m pytest -q
python run_report.py --from-workbook "Dealer Inventory File.xlsx" --date 2026-12-10 --no-history
```
