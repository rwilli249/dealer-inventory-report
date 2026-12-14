"""One scraper per dealer-website platform. Each exposes scrape(page, dealer) -> list[Vehicle]."""
from . import dealercom, dealerinspire, dealeron, teamvelocity

SCRAPERS = {
    "dealeron": dealeron.scrape,
    "dealercom": dealercom.scrape,
    "teamvelocity": teamvelocity.scrape,
    "dealerinspire": dealerinspire.scrape,
}
