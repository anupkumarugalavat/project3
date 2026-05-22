# 🔍 JobScan Germany

A desktop application that searches **69 German job portals simultaneously** and displays all results in one place — no browser tabs, no repeated searches.

![Python](https://img.shields.io/badge/Python-3.8+-blue?logo=python&logoColor=white)
![PyQt5](https://img.shields.io/badge/GUI-PyQt5-green)
![Portals](https://img.shields.io/badge/Portals-69-orange)
![License](https://img.shields.io/badge/License-MIT-lightgrey)

---

## Screenshot

> Type a job title → click Search → results stream in live from all portals at once.

---

## Features

- **69 portals** across 13 categories scanned in one click
- **Live results** stream in as each portal responds — no waiting for all to finish
- **4 public APIs** (Arbeitsagentur, Arbeitnow, EURES, Jooble) guarantee reliable results even when HTML scrapers are blocked
- **Per-portal status dots** — see every portal's state in real time (scanning / done / error)
- **Category tabs** — toggle portals by group (Official, Tech, Healthcare, Students, etc.)
- **One-click category filter** — select only the portals relevant to your field
- **Filter results** by portal after the scan
- **Open any listing** directly in your browser with one click
- Runs fully **locally** — no account, no API key, no data sent anywhere

---

## Portals covered

| Category | Count | Portals |
|---|---|---|
| 🏛 Official | 3 | Arbeitsagentur, INTERAMT, karriere.bund.de |
| 🌐 General | 11 | StepStone, Indeed.de, Monster.de, Stellenanzeigen.de, Jobware.de, jobs.de, Yourfirm.de, MeineStadt.de, Glassdoor.de, JobMESH, Jobstairs.de |
| 👔 Professional | 4 | LinkedIn.de, Xing, Experteer.de, Michael Page.de |
| 🚀 Tech / Startup | 9 | Arbeitnow, get-in-IT, Berlin Startup Jobs, Startup Sucht, Honeypot.io, Gründerszene, GermanTechJobs, Relocate.me, Workwise |
| 🔎 Aggregator | 7 | Joblift, Kimeta, JobNinja, Adzuna.de, Talent.com, Jooble, Heise Jobs |
| 🔬 STEM / Science | 5 | Jobvector, Ingenieur.de, it-jobs.de, EURAXESS, EuroEngineerJobs |
| 🏥 Healthcare | 3 | MediJobs.de, Krankenhaus.de, Pflegejobs.de |
| 📈 Finance / Marketing | 3 | eFinancialCareers, OMR Jobs, Dasauge.de |
| 🎓 Academic | 3 | Academics.de, Hochschulstellen.de, EURES |
| 🎒 Students / Grads | 9 | Staufenbiel, Absolventa, Jobmensa, StudentJob, Campusjäger, Azubiyo, Ausbildung.de, Berufsstart, Truffls |
| 🌍 International | 3 | EnglishJobs.de, TheLocal.de Jobs, Make it in Germany |
| ⏰ Part-time / Freelance | 5 | Zenjob, NebenJob.de, HeyJobs, Freelancermap.de, GULP.de |
| 🍳 Niche | 4 | GoodJobs, Gastrojobs.de, HotelCareer.de, Foodjobs.de |

---

## Requirements

- Python 3.8 or higher
- PyQt5

---

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/your-username/jobscan-germany.git
cd jobscan-germany

# 2. Install dependencies
pip install PyQt5

# 3. Run the app
python job_scanner_germany.py
```

---

## Usage

1. Type a **job title** in the search box (English or German — e.g. `Software Engineer`, `Krankenpfleger`, `Buchhalter`)
2. Optionally set a **city** (default: `Deutschland` for nationwide)
3. Select which **portals or categories** to scan using the tabs and checkboxes
4. Click **Search Jobs**
5. Results appear live — click **Open →** on any card to go to the original listing

### Tips

- Use the **category quick-select buttons** (Official, Tech, Healthcare…) to narrow your scan to relevant portals in one click
- The **dot grid** at the top shows live status for all 69 portals
- Portals marked with a public API badge are the most reliable — start with those if you're getting blocked
- German job titles often return more results than English ones on local portals

---

## How it works

Each portal runs in a **background thread** (`QThread`) so the UI stays responsive. Results emit a signal as soon as they arrive and are inserted into the results list immediately.

- **API-based portals** use documented public JSON endpoints (no scraping needed)
- **HTML-scraped portals** use `urllib` with rotating request headers to parse job cards via regex

```
Search query
    │
    ├── Arbeitsagentur API  ──► JSON results
    ├── Arbeitnow API       ──► JSON results
    ├── EURES API           ──► JSON results
    ├── Jooble API          ──► JSON results
    │
    └── 65 HTML portals     ──► regex parsing ──► job cards
```

---

## Adding a new portal

1. Add an entry to the `PORTALS` dict at the top of the file:

```python
"MyPortal.de": {"color": "#FF6600", "emoji": "🆕", "cat": "General", "api": False},
```

2. Add a scraper method to `ScrapeWorker`:

```python
def scrape_myportal(self):
    url = f"https://www.myportal.de/jobs?q={self.q()}&location={self.loc()}"
    return self.generic_scrape(
        "MyPortal.de", url,
        card_re=r'<article[^>]*class="[^"]*job[^"]*"[^>]*>(.*?)</article>',
        title_re=r'<h2[^>]*>.*?<a[^>]*href="([^"]*)"[^>]*>(.*?)</a>',
        base="https://www.myportal.de",
    )
```

3. Register it in the `scrapers` dict inside `ScrapeWorker.run()`:

```python
"MyPortal.de": self.scrape_myportal,
```

The UI (checkbox, status dot, filter dropdown) picks it up automatically.

---

## Notes

- Some portals (LinkedIn, Xing, Glassdoor) use bot detection and may not return results on every run. The API-based portals are unaffected.
- This tool is for **personal job searching only**. Respect each portal's terms of service.
- No data is stored, sent to any server, or logged anywhere. Everything runs on your machine.

---

## License

MIT — free to use, modify, and distribute.
