# SEO Migration QA Checker

![Python](https://img.shields.io/badge/Python-3.8+-3776AB?style=flat&logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

A Python CLI tool that validates SEO data integrity during WordPress plugin migrations (RankMath to SEOPress). It captures a baseline snapshot of SEO metrics before migration, then performs a full comparison after migration to surface regressions, broken links, and missing metadata.

Built to solve a real-world problem: plugin migrations can silently break titles, meta descriptions, canonical URLs, schema markup, and redirects across hundreds of pages. This tool catches those issues before they impact search rankings.

---

## Features

- **Pre/Post Migration Comparison** -- Captures baseline SEO state, then diffs against the post-migration site to detect regressions
- **Comprehensive SEO Validation** -- Checks title tags, meta descriptions, H1 tags, canonical URLs, schema markup, internal/external links, image alt text, and redirects
- **Severity Classification** -- Categorizes issues as Critical, High, Medium, or Low based on SEO impact
- **Smart Filtering** -- Distinguishes meaningful changes from minor formatting differences (whitespace, capitalization, trailing spaces)
- **HTML and CSV Reporting** -- Generates interactive HTML reports with executive summaries and exportable CSV data
- **Iterative Fix Verification** -- Post-migration scanner supports rescan cycles to validate fixes
- **Respectful Crawling** -- Configurable delays, timeouts, and page limits to avoid overwhelming target servers

## Tech Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.8+ |
| HTTP | requests |
| HTML Parsing | BeautifulSoup4, lxml |
| Configuration | PyYAML |
| Reports | HTML, CSV |
| Interface | Interactive CLI |

## Project Structure

```
SEO-Migration-QA-Checker/
├── seo_qa_checker.py              # Main entry point and CLI
├── config/
│   └── config.yaml                # Site URLs and validation settings
├── src/
│   ├── config_manager.py          # Configuration loading and validation
│   ├── custom_crawler.py          # Website crawler with rate limiting
│   ├── validator.py               # SEO validation rules engine
│   ├── report_generator.py        # HTML/CSV report generation
│   ├── post_migration_scanner.py  # Post-migration scan and comparison
│   ├── change_detector.py         # Before/after diff analysis
│   ├── consistency_checker.py     # Cross-page consistency validation
│   ├── redirect_validator.py      # Redirect chain verification
│   ├── backup_manager.py          # Baseline data management
│   ├── migration_summary.py       # Summary report generation
│   ├── screaming_frog.py          # Screaming Frog integration
│   ├── error_handler.py           # Centralized error handling
│   └── progress_indicator.py      # CLI progress display
├── data/                          # Baseline snapshots, comparisons, reports
├── logs/                          # Application logs
├── requirements.txt
└── LICENSE
```

## Installation

```bash
# Clone the repository
git clone https://github.com/ad02/SEO-Migration-QA-Checker.git
cd SEO-Migration-QA-Checker

# Create a virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

### 1. Configure target sites

Edit `config/config.yaml` and add your WordPress site URLs:

```yaml
sites:
  - 'https://example.com'
  - 'https://another-site.com'
```

### 2. Capture pre-migration baseline

Run the tool **before** switching from RankMath to SEOPress:

```bash
python seo_qa_checker.py
```

Select **Full Migration Workflow** and follow the prompts to capture your baseline.

### 3. Perform migration

Migrate from RankMath to SEOPress using the SEOPress import tool.

### 4. Run post-migration validation

Run the tool again. It automatically compares against the stored baseline and generates a report highlighting any SEO regressions.

### 5. Review and fix

Open the HTML report in `data/reports/`, fix flagged issues, then use the **Post-Migration Scanner** to rescan and verify fixes.

## Configuration

Key settings in `config/config.yaml`:

```yaml
crawl_delay: 1          # Seconds between requests
max_pages: 1000         # Max pages to crawl per site
timeout: 30             # Request timeout in seconds
report_formats: ['html', 'csv']

validation_rules:
  title_tags: true
  meta_descriptions: true
  h1_tags: true
  canonical_urls: true
  redirects: true
  broken_links: true
  images_alt_text: true
  structured_data: true
```

## License

This project is licensed under the [MIT License](LICENSE).

## Author

**Roland Dalaguit** -- [GitHub](https://github.com/ad02)
