#!/usr/bin/env python3
"""
Germany Job Scanner
Scans top German job portals for any job title you specify.
Portals: StepStone.de, Indeed.de, LinkedIn.de, Xing, Arbeitsagentur
"""

import sys
import re
import json
import urllib.parse
import urllib.request
from html import unescape
from datetime import datetime

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QScrollArea, QFrame,
    QProgressBar, QComboBox, QCheckBox, QMessageBox, QSplitter,
    QStackedWidget, QGridLayout, QSizePolicy
)
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, QTimer, QPropertyAnimation,
    QEasingCurve, QRect, QSize
)
from PyQt5.QtGui import (
    QFont, QColor, QPalette, QPixmap, QIcon, QCursor,
    QLinearGradient, QPainter, QBrush, QPen, QFontDatabase
)


# ─── Color Palette ────────────────────────────────────────────────────────────
C_BG        = "#0D0F14"
C_SURFACE   = "#161923"
C_CARD      = "#1E2330"
C_BORDER    = "#2A3145"
C_ACCENT    = "#4F8EF7"
C_ACCENT2   = "#7B5CF0"
C_SUCCESS   = "#22D3A3"
C_WARNING   = "#F5A623"
C_TEXT      = "#E8EAF0"
C_MUTED     = "#6B7590"
C_WHITE     = "#FFFFFF"

PORTALS = {
    "StepStone.de":    {"color": "#FF6B35", "emoji": "🟠"},
    "Indeed.de":       {"color": "#2164F3", "emoji": "🔵"},
    "LinkedIn.de":     {"color": "#0A66C2", "emoji": "🔷"},
    "Xing":            {"color": "#00A88E", "emoji": "🟢"},
    "Arbeitsagentur":  {"color": "#CC0000", "emoji": "🔴"},
}


# ─── Scraper Worker Thread ─────────────────────────────────────────────────────
class ScrapeWorker(QThread):
    job_found     = pyqtSignal(dict)
    portal_done   = pyqtSignal(str, int)
    finished      = pyqtSignal(int)
    error_signal  = pyqtSignal(str, str)

    def __init__(self, query, location, portals):
        super().__init__()
        self.query    = query
        self.location = location
        self.portals  = portals
        self._running = True

    def stop(self):
        self._running = False

    def fetch(self, url, referer=None):
        headers = {
            "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                               "AppleWebKit/537.36 (KHTML, like Gecko) "
                               "Chrome/124.0 Safari/537.36",
            "Accept":          "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.5",
        }
        if referer:
            headers["Referer"] = referer
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read().decode("utf-8", errors="replace")

    def parse_jobs_stepstone(self, html, query):
        jobs = []
        # Each job card pattern
        pattern = re.compile(
            r'<article[^>]*data-job-id="(\d+)"[^>]*>(.*?)</article>',
            re.DOTALL
        )
        title_re  = re.compile(r'<h2[^>]*>\s*<a[^>]*href="([^"]*)"[^>]*>\s*(.*?)\s*</a>', re.DOTALL)
        comp_re   = re.compile(r'data-testid="job-element-rich-text-company"[^>]*>\s*(.*?)\s*<', re.DOTALL)
        loc_re    = re.compile(r'data-testid="job-element-rich-text-location"[^>]*>\s*(.*?)\s*<', re.DOTALL)

        for m in pattern.finditer(html):
            job_id  = m.group(1)
            block   = m.group(2)
            tm      = title_re.search(block)
            if not tm:
                continue
            href    = "https://www.stepstone.de" + tm.group(1).strip()
            title   = re.sub(r'<[^>]+>', '', tm.group(2)).strip()
            company = ""
            loc     = ""
            cm = comp_re.search(block)
            if cm:
                company = re.sub(r'<[^>]+>', '', unescape(cm.group(1))).strip()
            lm = loc_re.search(block)
            if lm:
                loc = re.sub(r'<[^>]+>', '', unescape(lm.group(1))).strip()
            if title:
                jobs.append({
                    "portal":   "StepStone.de",
                    "title":    unescape(title),
                    "company":  company or "—",
                    "location": loc or self.location,
                    "url":      href,
                    "date":     "Recent",
                })
        return jobs

    def parse_jobs_indeed(self, html):
        jobs = []
        # Indeed embeds job data in a script tag as JSON
        m = re.search(r'window\.mosaic\.providerData\["mosaic-provider-jobcards"\]\s*=\s*(\{.*?\});', html, re.DOTALL)
        if m:
            try:
                data  = json.loads(m.group(1))
                cards = data.get("metaData", {}).get("mosaicProviderJobCardsModel", {}).get("results", [])
                for c in cards:
                    title   = c.get("title", "")
                    company = c.get("company", "")
                    loc     = c.get("formattedLocation", "")
                    key     = c.get("jobkey", "")
                    url     = f"https://de.indeed.com/viewjob?jk={key}" if key else "https://de.indeed.com"
                    date    = c.get("pubDate", "Recent")
                    if title:
                        jobs.append({
                            "portal":   "Indeed.de",
                            "title":    title,
                            "company":  company or "—",
                            "location": loc or self.location,
                            "url":      url,
                            "date":     str(date),
                        })
            except Exception:
                pass
        # Fallback: HTML parsing
        if not jobs:
            card_re = re.compile(r'<div[^>]*class="[^"]*job_seen_beacon[^"]*"[^>]*>(.*?)</div>\s*</div>\s*</div>', re.DOTALL)
            title_re = re.compile(r'<span[^>]*title="([^"]*)"')
            comp_re  = re.compile(r'<span[^>]*class="[^"]*companyName[^"]*"[^>]*>(.*?)</span>', re.DOTALL)
            link_re  = re.compile(r'href="(/rc/clk[^"]*|/pagead/clk[^"]*)"')
            for card in card_re.finditer(html):
                block = card.group(1)
                tm = title_re.search(block)
                cm = comp_re.search(block)
                lm = link_re.search(block)
                if tm:
                    jobs.append({
                        "portal":   "Indeed.de",
                        "title":    unescape(tm.group(1)),
                        "company":  re.sub(r'<[^>]+>', '', unescape(cm.group(1))).strip() if cm else "—",
                        "location": self.location,
                        "url":      "https://de.indeed.com" + lm.group(1) if lm else "https://de.indeed.com",
                        "date":     "Recent",
                    })
        return jobs

    def parse_jobs_linkedin(self, html):
        jobs = []
        card_re  = re.compile(r'<li[^>]*>(.*?base-card.*?)</li>', re.DOTALL)
        title_re = re.compile(r'class="[^"]*base-search-card__title[^"]*"[^>]*>\s*(.*?)\s*</h3>', re.DOTALL)
        comp_re  = re.compile(r'class="[^"]*base-search-card__subtitle[^"]*"[^>]*>.*?<a[^>]*>(.*?)</a>', re.DOTALL)
        loc_re   = re.compile(r'class="[^"]*job-search-card__location[^"]*"[^>]*>(.*?)</span>', re.DOTALL)
        link_re  = re.compile(r'href="(https://www\.linkedin\.com/jobs/view/[^?"]*)')
        for card in card_re.finditer(html):
            block = card.group(1)
            tm = title_re.search(block)
            cm = comp_re.search(block)
            lm = link_re.search(block)
            locm = loc_re.search(block)
            if tm:
                jobs.append({
                    "portal":   "LinkedIn.de",
                    "title":    re.sub(r'<[^>]+>', '', unescape(tm.group(1))).strip(),
                    "company":  re.sub(r'<[^>]+>', '', unescape(cm.group(1))).strip() if cm else "—",
                    "location": re.sub(r'<[^>]+>', '', unescape(locm.group(1))).strip() if locm else self.location,
                    "url":      lm.group(1) if lm else "https://www.linkedin.com/jobs",
                    "date":     "Recent",
                })
        return jobs

    def parse_jobs_xing(self, html):
        jobs = []
        # XING uses JSON in script tags
        m = re.search(r'"jobList"\s*:\s*\{"items"\s*:\s*(\[.*?\])\s*,\s*"total"', html, re.DOTALL)
        if m:
            try:
                items = json.loads(m.group(1))
                for item in items:
                    job   = item.get("job", item)
                    title = job.get("title", "")
                    comp  = job.get("companyName", "") or (job.get("company") or {}).get("name", "")
                    loc   = job.get("city", "") or job.get("location", "")
                    slug  = job.get("slug", "") or job.get("id", "")
                    url   = f"https://www.xing.com/jobs/show/{slug}" if slug else "https://www.xing.com/jobs"
                    if title:
                        jobs.append({
                            "portal":   "Xing",
                            "title":    title,
                            "company":  comp or "—",
                            "location": loc or self.location,
                            "url":      url,
                            "date":     "Recent",
                        })
            except Exception:
                pass
        return jobs

    def parse_jobs_arbeitsagentur(self, html):
        jobs = []
        # Arbeitsagentur API returns JSON
        try:
            data   = json.loads(html)
            offers = data.get("stellenangebote", [])
            for o in offers:
                title   = o.get("titel", "")
                company = o.get("arbeitgeber", "—")
                loc     = o.get("arbeitsort", {}).get("ort", self.location)
                ref_num = o.get("refnr", "")
                url     = f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref_num}" if ref_num else "https://www.arbeitsagentur.de"
                date    = o.get("eintrittsdatum", "Recent") or "Recent"
                if title:
                    jobs.append({
                        "portal":   "Arbeitsagentur",
                        "title":    title,
                        "company":  company,
                        "location": loc,
                        "url":      url,
                        "date":     date[:10] if len(date) > 10 else date,
                    })
        except Exception:
            pass
        return jobs

    def scrape_stepstone(self):
        q   = urllib.parse.quote_plus(self.query)
        loc = urllib.parse.quote_plus(self.location)
        url = f"https://www.stepstone.de/jobs/{q}/in-{loc}?radius=30&sort=2"
        try:
            html = self.fetch(url)
            return self.parse_jobs_stepstone(html, self.query)
        except Exception as e:
            self.error_signal.emit("StepStone.de", str(e))
            return []

    def scrape_indeed(self):
        q   = urllib.parse.quote_plus(self.query)
        loc = urllib.parse.quote_plus(self.location)
        url = f"https://de.indeed.com/jobs?q={q}&l={loc}&sort=date"
        try:
            html = self.fetch(url)
            return self.parse_jobs_indeed(html)
        except Exception as e:
            self.error_signal.emit("Indeed.de", str(e))
            return []

    def scrape_linkedin(self):
        q   = urllib.parse.quote_plus(self.query)
        loc = urllib.parse.quote_plus(self.location + ", Germany")
        url = f"https://www.linkedin.com/jobs/search/?keywords={q}&location={loc}&sortBy=DD"
        try:
            html = self.fetch(url)
            return self.parse_jobs_linkedin(html)
        except Exception as e:
            self.error_signal.emit("LinkedIn.de", str(e))
            return []

    def scrape_xing(self):
        q   = urllib.parse.quote_plus(self.query)
        loc = urllib.parse.quote_plus(self.location)
        url = f"https://www.xing.com/jobs/search?keywords={q}&location={loc}&radius=30"
        try:
            html = self.fetch(url)
            return self.parse_jobs_xing(html)
        except Exception as e:
            self.error_signal.emit("Xing", str(e))
            return []

    def scrape_arbeitsagentur(self):
        q   = urllib.parse.quote_plus(self.query)
        loc = urllib.parse.quote_plus(self.location)
        url = (
            f"https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobs"
            f"?was={q}&wo={loc}&umkreis=30&angebotsart=1&page=1&size=25"
        )
        headers = {
            "User-Agent": "Mozilla/5.0",
            "X-API-Key":  "jobboerse-jobsuche",
        }
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as r:
                html = r.read().decode("utf-8", errors="replace")
            return self.parse_jobs_arbeitsagentur(html)
        except Exception as e:
            self.error_signal.emit("Arbeitsagentur", str(e))
            return []

    def run(self):
        scrapers = {
            "StepStone.de":   self.scrape_stepstone,
            "Indeed.de":      self.scrape_indeed,
            "LinkedIn.de":    self.scrape_linkedin,
            "Xing":           self.scrape_xing,
            "Arbeitsagentur": self.scrape_arbeitsagentur,
        }
        total = 0
        for portal, fn in scrapers.items():
            if not self._running:
                break
            if portal not in self.portals:
                continue
            jobs = fn()
            for job in jobs:
                if self._running:
                    self.job_found.emit(job)
            self.portal_done.emit(portal, len(jobs))
            total += len(jobs)
        self.finished.emit(total)


# ─── Job Card Widget ───────────────────────────────────────────────────────────
class JobCard(QFrame):
    def __init__(self, job, parent=None):
        super().__init__(parent)
        self.job = job
        self.url = job["url"]
        self._setup_ui()

    def _setup_ui(self):
        portal_info = PORTALS.get(self.job["portal"], {"color": C_ACCENT, "emoji": "🔹"})
        color       = portal_info["color"]
        emoji       = portal_info["emoji"]

        self.setFixedHeight(110)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setStyleSheet(f"""
            JobCard {{
                background: {C_CARD};
                border: 1px solid {C_BORDER};
                border-left: 4px solid {color};
                border-radius: 10px;
            }}
            JobCard:hover {{
                background: #252B3D;
                border-color: {color};
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(14)

        # Portal badge
        badge = QLabel(emoji)
        badge.setFixedSize(36, 36)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(f"""
            background: {color}22;
            border: 1px solid {color}55;
            border-radius: 8px;
            font-size: 18px;
        """)
        layout.addWidget(badge)

        # Info block
        info = QVBoxLayout()
        info.setSpacing(3)

        title = QLabel(self.job["title"])
        title.setStyleSheet(f"color: {C_WHITE}; font-size: 14px; font-weight: 700;")
        title.setMaximumWidth(420)

        company_loc = QLabel(f"🏢 {self.job['company']}   📍 {self.job['location']}")
        company_loc.setStyleSheet(f"color: {C_MUTED}; font-size: 11px;")

        portal_date = QLabel(f"{emoji} {self.job['portal']}   🗓 {self.job['date']}")
        portal_date.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 600;")

        info.addWidget(title)
        info.addWidget(company_loc)
        info.addWidget(portal_date)
        layout.addLayout(info)
        layout.addStretch()

        # Open button
        btn = QPushButton("Open →")
        btn.setFixedSize(80, 32)
        btn.setCursor(QCursor(Qt.PointingHandCursor))
        btn.setStyleSheet(f"""
            QPushButton {{
                background: {color}22;
                color: {color};
                border: 1px solid {color};
                border-radius: 6px;
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background: {color}44;
            }}
        """)
        btn.clicked.connect(self.open_url)
        layout.addWidget(btn)

    def open_url(self):
        import webbrowser
        webbrowser.open(self.url)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.open_url()


# ─── Portal Toggle Checkbox ────────────────────────────────────────────────────
class PortalToggle(QCheckBox):
    def __init__(self, name, color, parent=None):
        super().__init__(name, parent)
        self.setChecked(True)
        self.setStyleSheet(f"""
            QCheckBox {{
                color: {C_TEXT};
                font-size: 12px;
                font-weight: 600;
                spacing: 6px;
            }}
            QCheckBox::indicator {{
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 2px solid {color};
            }}
            QCheckBox::indicator:checked {{
                background: {color};
            }}
            QCheckBox::indicator:unchecked {{
                background: transparent;
            }}
        """)


# ─── Main Window ──────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("JobScan Germany")
        self.setMinimumSize(900, 700)
        self.resize(1100, 780)
        self.worker     = None
        self.all_jobs   = []
        self.filter_portal = "All"
        self._setup_ui()
        self._apply_theme()

    def _apply_theme(self):
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background: {C_BG};
                color: {C_TEXT};
                font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
            }}
            QScrollBar:vertical {{
                background: {C_SURFACE};
                width: 8px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {C_BORDER};
                border-radius: 4px;
                min-height: 30px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {C_ACCENT};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
        """)

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ──
        header = QFrame()
        header.setFixedHeight(72)
        header.setStyleSheet(f"""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 {C_ACCENT2}, stop:1 {C_ACCENT});
        """)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(28, 0, 28, 0)

        logo = QLabel("🔍  JobScan Germany")
        logo.setStyleSheet("color: white; font-size: 22px; font-weight: 800; letter-spacing: 1px;")
        hl.addWidget(logo)
        hl.addStretch()

        tagline = QLabel("Scan all major German job portals in one click")
        tagline.setStyleSheet("color: rgba(255,255,255,0.75); font-size: 12px;")
        hl.addWidget(tagline)
        root.addWidget(header)

        # ── Search Bar ──
        search_frame = QFrame()
        search_frame.setStyleSheet(f"background: {C_SURFACE}; border-bottom: 1px solid {C_BORDER};")
        sl = QVBoxLayout(search_frame)
        sl.setContentsMargins(28, 16, 28, 16)
        sl.setSpacing(12)

        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText("Job title, e.g. Software Engineer, Data Analyst, Buchhalter …")
        self.query_input.setFixedHeight(44)
        self.query_input.setStyleSheet(f"""
            QLineEdit {{
                background: {C_CARD};
                border: 1.5px solid {C_BORDER};
                border-radius: 8px;
                color: {C_WHITE};
                font-size: 14px;
                padding: 0 14px;
            }}
            QLineEdit:focus {{
                border-color: {C_ACCENT};
            }}
        """)
        self.query_input.returnPressed.connect(self.start_search)
        row1.addWidget(self.query_input, 3)

        self.location_input = QLineEdit()
        self.location_input.setPlaceholderText("City (e.g. Berlin, München, Hamburg)")
        self.location_input.setText("Deutschland")
        self.location_input.setFixedHeight(44)
        self.location_input.setStyleSheet(f"""
            QLineEdit {{
                background: {C_CARD};
                border: 1.5px solid {C_BORDER};
                border-radius: 8px;
                color: {C_WHITE};
                font-size: 14px;
                padding: 0 14px;
            }}
            QLineEdit:focus {{
                border-color: {C_ACCENT};
            }}
        """)
        self.location_input.returnPressed.connect(self.start_search)
        row1.addWidget(self.location_input, 1)

        self.search_btn = QPushButton("Search Jobs")
        self.search_btn.setFixedSize(140, 44)
        self.search_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.search_btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {C_ACCENT2}, stop:1 {C_ACCENT});
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #9068FF, stop:1 #6AA0FF);
            }}
            QPushButton:disabled {{
                background: {C_BORDER};
                color: {C_MUTED};
            }}
        """)
        self.search_btn.clicked.connect(self.start_search)
        row1.addWidget(self.search_btn)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setFixedSize(80, 44)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.stop_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {C_MUTED};
                border: 1.5px solid {C_BORDER};
                border-radius: 8px;
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton:enabled {{
                color: #FF6B6B;
                border-color: #FF6B6B;
            }}
            QPushButton:enabled:hover {{
                background: #FF6B6B22;
            }}
        """)
        self.stop_btn.clicked.connect(self.stop_search)
        row1.addWidget(self.stop_btn)

        sl.addLayout(row1)

        # Portal toggles
        row2 = QHBoxLayout()
        row2.setSpacing(16)
        pl = QLabel("Portals:")
        pl.setStyleSheet(f"color: {C_MUTED}; font-size: 12px;")
        row2.addWidget(pl)

        self.portal_toggles = {}
        for name, info in PORTALS.items():
            cb = PortalToggle(name, info["color"])
            self.portal_toggles[name] = cb
            row2.addWidget(cb)

        row2.addStretch()

        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["All Portals", "StepStone.de", "Indeed.de", "LinkedIn.de", "Xing", "Arbeitsagentur"])
        self.filter_combo.setFixedHeight(32)
        self.filter_combo.setStyleSheet(f"""
            QComboBox {{
                background: {C_CARD};
                border: 1px solid {C_BORDER};
                border-radius: 6px;
                color: {C_TEXT};
                font-size: 12px;
                padding: 0 10px;
                min-width: 130px;
            }}
            QComboBox::drop-down {{
                border: none;
                padding-right: 8px;
            }}
            QComboBox QAbstractItemView {{
                background: {C_CARD};
                border: 1px solid {C_BORDER};
                color: {C_TEXT};
                selection-background-color: {C_ACCENT};
            }}
        """)
        self.filter_combo.currentTextChanged.connect(self.apply_filter)
        row2.addWidget(QLabel("Filter:"))
        row2.addWidget(self.filter_combo)

        sl.addLayout(row2)
        root.addWidget(search_frame)

        # ── Progress Bar ──
        self.progress = QProgressBar()
        self.progress.setFixedHeight(3)
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.progress.hide()
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background: {C_SURFACE};
                border: none;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {C_ACCENT2}, stop:1 {C_ACCENT});
            }}
        """)
        root.addWidget(self.progress)

        # ── Status bar ──
        status_frame = QFrame()
        status_frame.setFixedHeight(36)
        status_frame.setStyleSheet(f"background: {C_SURFACE}; border-bottom: 1px solid {C_BORDER};")
        stl = QHBoxLayout(status_frame)
        stl.setContentsMargins(28, 0, 28, 0)

        self.status_lbl = QLabel("Enter a job title and click Search Jobs")
        self.status_lbl.setStyleSheet(f"color: {C_MUTED}; font-size: 12px;")
        stl.addWidget(self.status_lbl)
        stl.addStretch()

        self.count_lbl = QLabel("")
        self.count_lbl.setStyleSheet(f"color: {C_SUCCESS}; font-size: 12px; font-weight: 700;")
        stl.addWidget(self.count_lbl)
        root.addWidget(status_frame)

        # ── Results Scroll Area ──
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.results_widget = QWidget()
        self.results_layout = QVBoxLayout(self.results_widget)
        self.results_layout.setContentsMargins(28, 20, 28, 20)
        self.results_layout.setSpacing(8)
        self.results_layout.addStretch()

        self.scroll.setWidget(self.results_widget)
        root.addWidget(self.scroll, 1)

        # ── Empty state ──
        self._show_empty_state()

    def _show_empty_state(self):
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.setAlignment(Qt.AlignCenter)
        el.setSpacing(12)

        icon = QLabel("🇩🇪")
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet("font-size: 64px;")
        el.addWidget(icon)

        t1 = QLabel("Search Jobs Across Germany")
        t1.setAlignment(Qt.AlignCenter)
        t1.setStyleSheet(f"color: {C_TEXT}; font-size: 22px; font-weight: 700;")
        el.addWidget(t1)

        t2 = QLabel("Scanning StepStone · Indeed · LinkedIn · Xing · Arbeitsagentur simultaneously")
        t2.setAlignment(Qt.AlignCenter)
        t2.setStyleSheet(f"color: {C_MUTED}; font-size: 13px;")
        el.addWidget(t2)

        self.results_layout.insertWidget(0, empty)
        self.empty_widget = empty

    def get_selected_portals(self):
        return [name for name, cb in self.portal_toggles.items() if cb.isChecked()]

    def start_search(self):
        query    = self.query_input.text().strip()
        location = self.location_input.text().strip() or "Deutschland"
        portals  = self.get_selected_portals()

        if not query:
            self.query_input.setFocus()
            self.status_lbl.setText("⚠️  Please enter a job title first.")
            return
        if not portals:
            self.status_lbl.setText("⚠️  Please select at least one portal.")
            return

        # Clear results
        self.all_jobs = []
        self.clear_results()
        self.filter_combo.setCurrentIndex(0)

        self.search_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress.show()
        self.status_lbl.setText(f"🔍  Scanning {len(portals)} portals for \"{query}\" in {location}…")
        self.count_lbl.setText("")

        self.worker = ScrapeWorker(query, location, portals)
        self.worker.job_found.connect(self.on_job_found)
        self.worker.portal_done.connect(self.on_portal_done)
        self.worker.finished.connect(self.on_finished)
        self.worker.error_signal.connect(self.on_error)
        self.worker.start()

    def stop_search(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.status_lbl.setText("⏹  Search stopped.")
        self._reset_controls()

    def clear_results(self):
        while self.results_layout.count() > 1:
            item = self.results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def on_job_found(self, job):
        self.all_jobs.append(job)
        portal_filter = self.filter_combo.currentText()
        if portal_filter in ("All Portals", job["portal"]):
            card = JobCard(job)
            self.results_layout.insertWidget(self.results_layout.count() - 1, card)
        self.count_lbl.setText(f"{len(self.all_jobs)} jobs found")

    def on_portal_done(self, portal, count):
        emoji = PORTALS.get(portal, {}).get("emoji", "●")
        self.status_lbl.setText(f"{emoji}  {portal} → {count} jobs found, scanning next portal…")

    def on_error(self, portal, msg):
        emoji = PORTALS.get(portal, {}).get("emoji", "●")
        print(f"[{portal}] Error: {msg}")

    def on_finished(self, total):
        self._reset_controls()
        ts = datetime.now().strftime("%H:%M:%S")
        self.status_lbl.setText(f"✅  Scan complete at {ts}")
        self.count_lbl.setText(f"{total} total jobs found")
        if total == 0:
            self.status_lbl.setText("⚠️  No jobs found. Try different keywords or portals.")

    def _reset_controls(self):
        self.search_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress.hide()

    def apply_filter(self, text):
        self.clear_results()
        portal = None if text == "All Portals" else text
        shown  = 0
        for job in self.all_jobs:
            if portal is None or job["portal"] == portal:
                card = JobCard(job)
                self.results_layout.insertWidget(self.results_layout.count() - 1, card)
                shown += 1
        self.count_lbl.setText(f"{shown} of {len(self.all_jobs)} jobs shown")

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(2000)
        event.accept()


# ─── Entry Point ──────────────────────────────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("JobScan Germany")
    app.setStyle("Fusion")

    # Dark palette
    palette = QPalette()
    palette.setColor(QPalette.Window,          QColor(C_BG))
    palette.setColor(QPalette.WindowText,      QColor(C_TEXT))
    palette.setColor(QPalette.Base,            QColor(C_SURFACE))
    palette.setColor(QPalette.AlternateBase,   QColor(C_CARD))
    palette.setColor(QPalette.ToolTipBase,     QColor(C_CARD))
    palette.setColor(QPalette.ToolTipText,     QColor(C_TEXT))
    palette.setColor(QPalette.Text,            QColor(C_TEXT))
    palette.setColor(QPalette.Button,          QColor(C_CARD))
    palette.setColor(QPalette.ButtonText,      QColor(C_TEXT))
    palette.setColor(QPalette.Highlight,       QColor(C_ACCENT))
    palette.setColor(QPalette.HighlightedText, QColor(C_WHITE))
    app.setPalette(palette)

    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
