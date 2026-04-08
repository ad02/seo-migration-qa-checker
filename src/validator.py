"""
SEO Data Validation and Comparison Engine
Compares baseline and post-migration crawl data to identify changes and issues
"""

import json
import logging
from typing import Dict, List, Any, Optional, Tuple, Set
from pathlib import Path
from dataclasses import dataclass, asdict
from urllib.parse import urlparse
import difflib
import re
from collections import defaultdict
import pandas as pd
from datetime import datetime

@dataclass
class ValidationIssue:
    """Represents a validation issue found during comparison"""
    severity: str  # 'critical', 'high', 'medium', 'low'
    category: str  # 'seo', 'technical', 'content', 'structure'
    issue_type: str
    url: str
    description: str
    baseline_value: Any = None
    current_value: Any = None
    recommendation: str = ""
    change_type: str = ""  # New field for categorizing the type of change

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class SEOValidator:
    """Main validation engine for comparing SEO data between crawls"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Initialize validation thresholds from config
        self.thresholds = config.get('validation', {}).get('thresholds', {})

    def _detect_change_type(self, baseline_value: str, current_value: str, issue_type: str) -> str:
        """Detect the type of change between baseline and current values"""
        if not baseline_value or not current_value:
            if not baseline_value and current_value:
                return "added"
            elif baseline_value and not current_value:
                return "removed"
            else:
                return "unknown"

        # Convert to strings for comparison
        baseline_str = str(baseline_value).strip()
        current_str = str(current_value).strip()

        if baseline_str == current_str:
            return "no_change"

        # For title-specific changes
        if issue_type == "title_change":
            # Check for capitalization-only changes
            if baseline_str.lower() == current_str.lower():
                return "capitalization"

            # Check for whitespace changes
            baseline_clean = ' '.join(baseline_str.split())
            current_clean = ' '.join(current_str.split())
            if baseline_clean == current_clean:
                return "spacing"

            # Check for minor punctuation changes
            import re
            baseline_alpha = re.sub(r'[^a-zA-Z0-9\s]', '', baseline_str.lower())
            current_alpha = re.sub(r'[^a-zA-Z0-9\s]', '', current_str.lower())
            if baseline_alpha == current_alpha:
                return "punctuation"

            # Check for word reordering
            baseline_words = set(baseline_str.lower().split())
            current_words = set(current_str.lower().split())
            if baseline_words == current_words:
                return "word_order"

            # Check for minor wording changes (similar word sets)
            common_words = baseline_words & current_words
            total_words = baseline_words | current_words
            if len(common_words) / len(total_words) > 0.7:
                return "minor_wording"

            return "major_content"

        # For meta description changes
        elif issue_type == "meta_description_change":
            if baseline_str.lower() == current_str.lower():
                return "capitalization"
            elif baseline_str.replace(' ', '') == current_str.replace(' ', ''):
                return "spacing"
            else:
                return "content"

        # For redirect changes
        elif "redirect" in issue_type:
            return "redirect_config"

        # For meta robots changes
        elif "meta_robots" in issue_type:
            return "directive_change"

        # For sitemap changes
        elif "sitemap" in issue_type:
            if issue_type == "sitemap_file_renamed":
                # Check if it's a RankMath to SEOPress pattern (file.xml → file1.xml)
                if baseline_str and current_str:
                    import re
                    if re.match(r'^(.+)\.xml$', baseline_str) and re.match(r'^(.+)1\.xml$', current_str):
                        baseline_base = baseline_str.replace('.xml', '')
                        current_base = current_str.replace('1.xml', '')
                        if baseline_base == current_base:
                            return "plugin_migration"
                return "sitemap_rename"
            elif "sitemap_url" in issue_type:
                return "sitemap_content"
            else:
                return "sitemap_config"

        # Default categorization
        return "content"

    def _get_site_name(self, url: str) -> str:
        """Extract site name from URL for file naming - matches crawler logic"""
        import re
        from urllib.parse import urlparse
        parsed = urlparse(url)
        domain = parsed.netloc.replace('www.', '')
        sanitized = re.sub(r'[^\w\-_.]', '_', domain)
        return sanitized

    def _is_webpage_url(self, url: str) -> bool:
        """Determine if URL represents a webpage (not an asset like images, JS, CSS)"""
        if not url:
            return False

        # Parse URL to get the path
        from urllib.parse import urlparse
        parsed = urlparse(url)
        path = parsed.path.lower()

        # Asset file extensions to exclude
        asset_extensions = {
            # Images
            '.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.ico', '.bmp',
            # Scripts and styles
            '.js', '.css', '.map',
            # Documents and files
            '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.zip', '.rar',
            # Media
            '.mp3', '.mp4', '.avi', '.mov', '.wmv', '.flv',
            # Other assets
            '.xml', '.txt', '.json', '.csv'
        }

        # Check if URL ends with asset extension
        for ext in asset_extensions:
            if path.endswith(ext):
                return False

        # Exclude common WordPress asset paths
        asset_paths = [
            '/wp-content/uploads/',
            '/wp-includes/js/',
            '/wp-includes/css/',
            '/wp-content/themes/',
            '/wp-content/plugins/',
            '/wp-admin/',
            '/wp-json/'
        ]

        for asset_path in asset_paths:
            if asset_path in path:
                return False

        # Exclude URLs with query parameters that look like versioned assets
        if parsed.query and ('ver=' in parsed.query or 'v=' in parsed.query):
            return False

        return True

    def _format_timestamp(self, timestamp_str: str) -> str:
        """Convert timestamp from 'YYYY-MM-DD HH:MM:SS' to 'YYYYMMDD_HHMMSS' format"""
        if not timestamp_str:
            return datetime.now().strftime('%Y%m%d_%H%M%S')

        try:
            # Handle both formats: '2025-09-22 09:34:10' and already formatted '20250922_093410'
            if '_' in timestamp_str and len(timestamp_str) == 15:
                return timestamp_str  # Already formatted
            elif '-' in timestamp_str and ':' in timestamp_str:
                # Convert from '2025-09-22 09:34:10' to '20250922_093410'
                dt = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                return dt.strftime('%Y%m%d_%H%M%S')
            else:
                # Fallback: assume it's already in the right format or use current time
                return timestamp_str if len(timestamp_str) == 15 else datetime.now().strftime('%Y%m%d_%H%M%S')
        except Exception as e:
            self.logger.warning(f"Error formatting timestamp '{timestamp_str}': {e}")
            return datetime.now().strftime('%Y%m%d_%H%M%S')

    def compare_site_data(self, site_url: str, current_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Compare current site data with baseline data"""
        try:
            # Validate input parameters
            if not site_url:
                raise ValueError("Site URL cannot be empty")
            
            # Load baseline data - look for the most recent baseline file
            crawl_data_dir = Path(self.config['data']['directories']['crawl_data'])
            # Make sure we have the full path
            if not crawl_data_dir.is_absolute():
                crawl_data_dir = Path(self.config['data']['base_directory']) / crawl_data_dir
            site_name = self._get_site_name(site_url)
            
            self.logger.debug(f"Looking for baseline files with pattern: {site_name}_baseline_crawl_*.json")
            self.logger.debug(f"Crawl data directory: {crawl_data_dir}")
            
            # Find the most recent baseline file for this site
            baseline_files = list(crawl_data_dir.glob(f"{site_name}_baseline_crawl_*.json"))
            self.logger.debug(f"Found baseline files: {baseline_files}")
            
            if not baseline_files:
                self.logger.error(f"No baseline data found for {site_url} (pattern: {site_name}_baseline_crawl_*.json)")
                return {
                    'error': f'No baseline data found for {site_url}',
                    'site_url': site_url
                }
            
            # Get the most recent baseline file
            baseline_path = max(baseline_files, key=lambda p: p.stat().st_mtime)
            self.logger.info(f"Using baseline file: {baseline_path}")
            
            with open(baseline_path, 'r', encoding='utf-8') as f:
                baseline_data = json.load(f)
            
            # If current_data not provided, load from validation crawl
            if current_data is None:
                # Find the most recent validation file for this site
                validation_files = list(crawl_data_dir.glob(f"{site_name}_validation_crawl_*.json"))
                self.logger.debug(f"Found validation files: {validation_files}")
                
                if not validation_files:
                    self.logger.error(f"No validation data found for {site_url} (pattern: {site_name}_validation_crawl_*.json)")
                    return {
                        'error': f'No validation data found for {site_url}',
                        'site_url': site_url
                    }
                
                # Get the most recent validation file
                validation_path = max(validation_files, key=lambda p: p.stat().st_mtime)
                self.logger.info(f"Using validation file: {validation_path}")
                
                with open(validation_path, 'r', encoding='utf-8') as f:
                    current_data = json.load(f)
            
            # Perform validation comparison
            return self.validate_migration(baseline_data, current_data)
            
        except Exception as e:
            self.logger.error(f"Error comparing site data for {site_url}: {e}")
            return {
                'error': str(e),
                'site_url': site_url
            }

    def validate_migration(self, baseline_data: Dict[str, Any],
                          current_data: Dict[str, Any]) -> Dict[str, Any]:
        """Main validation method comparing baseline and current crawl data"""

        # Debug: Log data types and structure
        self.logger.debug(f"Baseline data type: {type(baseline_data)}")
        self.logger.debug(f"Current data type: {type(current_data)}")

        # Validate that both parameters are dictionaries
        if not isinstance(baseline_data, dict):
            self.logger.error(f"Baseline data is not a dictionary: {type(baseline_data)}")
            return {
                'error': f'Invalid baseline data type: {type(baseline_data)}',
                'site_url': current_data.get('site_url', '') if isinstance(current_data, dict) else ''
            }

        if not isinstance(current_data, dict):
            self.logger.error(f"Current data is not a dictionary: {type(current_data)}")
            return {
                'error': f'Invalid current data type: {type(current_data)}',
                'site_url': baseline_data.get('site_url', '') if isinstance(baseline_data, dict) else ''
            }

        self.logger.info(f"Starting validation for {current_data.get('site_url', 'unknown site')}")
        
        validation_results = {
            'site_url': current_data.get('site_url', ''),
            'validation_timestamp': self._format_timestamp(current_data.get('timestamp') or current_data.get('crawl_timestamp') or datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
            'baseline_timestamp': self._format_timestamp(baseline_data.get('timestamp') or baseline_data.get('crawl_timestamp', '')),
            'summary': {
                'total_issues': 0,
                'critical_issues': 0,
                'high_issues': 0,
                'medium_issues': 0,
                'low_issues': 0,
                'categories': defaultdict(int)
            },
            'issues': [],
            'statistics': {},
            'recommendations': []
        }
        
        try:
            # Validate page structure and availability
            structure_issues = self._validate_page_structure(baseline_data, current_data)
            validation_results['issues'].extend(structure_issues)
            
            # Validate SEO elements
            seo_issues = self._validate_seo_elements(baseline_data, current_data)
            validation_results['issues'].extend(seo_issues)
            
            # Validate technical SEO
            technical_issues = self._validate_technical_seo(baseline_data, current_data)
            validation_results['issues'].extend(technical_issues)
            
            # Validate content changes
            content_issues = self._validate_content_changes(baseline_data, current_data)
            validation_results['issues'].extend(content_issues)
            
            # Validate response codes and redirects
            response_issues = self._validate_response_codes(baseline_data, current_data)
            validation_results['issues'].extend(response_issues)
            
            # Validate images and media
            media_issues = self._validate_media_elements(baseline_data, current_data)
            validation_results['issues'].extend(media_issues)
            
            # Validate schema markup
            schema_issues = self._validate_schema_markup(baseline_data, current_data)
            validation_results['issues'].extend(schema_issues)

            # Validate sitemap changes
            sitemap_issues = self._validate_sitemap_changes(baseline_data, current_data)
            validation_results['issues'].extend(sitemap_issues)

            # Validate redirect chain changes
            redirect_issues = self._validate_redirect_changes(baseline_data, current_data)
            validation_results['issues'].extend(redirect_issues)
            
            # Calculate statistics and summary
            self._calculate_validation_summary(validation_results)
            
            # Generate recommendations
            validation_results['recommendations'] = self._generate_recommendations(validation_results)
            
            self.logger.info(f"Validation completed: {validation_results['summary']['total_issues']} issues found")
            
        except Exception as e:
            self.logger.error(f"Error during validation: {e}")
            validation_results['error'] = str(e)
        
        return validation_results
    
    def _validate_page_structure(self, baseline_data: Dict[str, Any],
                                current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate page structure and availability changes"""
        issues = []

        # Debug: Check the structure of results data - handle different data formats
        baseline_results = baseline_data.get('results', []) or baseline_data.get('pages', [])
        current_results = current_data.get('results', []) or current_data.get('pages', [])

        self.logger.debug(f"Baseline results type: {type(baseline_results)}, length: {len(baseline_results) if isinstance(baseline_results, list) else 'N/A'}")
        self.logger.debug(f"Current results type: {type(current_results)}, length: {len(current_results) if isinstance(current_results, list) else 'N/A'}")

        # Ensure results are lists
        if not isinstance(baseline_results, list):
            self.logger.error(f"Baseline results is not a list: {type(baseline_results)}")
            baseline_results = []

        if not isinstance(current_results, list):
            self.logger.error(f"Current results is not a list: {type(current_results)}")
            current_results = []

        # Get page URLs from both datasets - with error handling and filtering
        try:
            baseline_urls = set()
            for page in baseline_results:
                if isinstance(page, dict):
                    try:
                        url = page.get('url')
                        if url and self._is_webpage_url(url):
                            baseline_urls.add(url)
                    except Exception as e:
                        self.logger.warning(f"Error processing baseline page data: {e}, page: {page}")
                        continue
            
            current_urls = set()
            for page in current_results:
                if isinstance(page, dict):
                    try:
                        url = page.get('url')
                        if url and self._is_webpage_url(url):
                            current_urls.add(url)
                    except Exception as e:
                        self.logger.warning(f"Error processing current page data: {e}, page: {page}")
                        continue
                        
        except Exception as e:
            self.logger.error(f"Error extracting URLs from results: {e}")
            return issues

        self.logger.info(f"Filtered URLs - Baseline: {len(baseline_urls)} pages, Current: {len(current_urls)} pages")

        # Check for missing pages
        missing_pages = baseline_urls - current_urls
        for url in missing_pages:
            issues.append(ValidationIssue(
                severity='critical',
                category='structure',
                issue_type='missing_page',
                url=url,
                description=f"Page missing after migration: {url}",
                baseline_value='exists',
                current_value='missing',
                recommendation="Investigate why this page is no longer accessible. Check redirects or restore the page."
            ))
        
        # Check for new pages (might indicate URL structure changes)
        new_pages = current_urls - baseline_urls
        if len(new_pages) > self.thresholds.get('max_new_pages', 50):
            for url in list(new_pages)[:10]:  # Limit to first 10 for reporting
                issues.append(ValidationIssue(
                    severity='medium',
                    category='structure',
                    issue_type='new_page',
                    url=url,
                    description=f"New page detected: {url}",
                    baseline_value='not_exists',
                    current_value='exists',
                    recommendation="Verify this is an intentional addition and not a URL structure issue."
                ))
        
        # Check for significant changes in page count
        baseline_count = len(baseline_urls)
        current_count = len(current_urls)
        change_percentage = abs(current_count - baseline_count) / baseline_count * 100 if baseline_count > 0 else 0
        
        if change_percentage > self.thresholds.get('max_page_count_change', 10):
            issues.append(ValidationIssue(
                severity='high' if change_percentage > 25 else 'medium',
                category='structure',
                issue_type='page_count_change',
                url=current_data.get('site_url', ''),
                description=f"Significant change in page count: {baseline_count} → {current_count} ({change_percentage:.1f}% change)",
                baseline_value=baseline_count,
                current_value=current_count,
                recommendation="Review site structure changes and ensure all important pages are accessible."
            ))
        
        return issues
    
    def _validate_seo_elements(self, baseline_data: Dict[str, Any], 
                              current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate SEO elements like titles, meta descriptions, H1 tags"""
        issues = []
        
        # Create URL-based lookups for both datasets - with error handling
        baseline_results = baseline_data.get('results', [])
        current_results = current_data.get('results', [])

        # Ensure we have valid data structures
        if not isinstance(baseline_results, list):
            self.logger.error(f"Baseline results not a list in SEO validation: {type(baseline_results)}")
            baseline_results = []

        if not isinstance(current_results, list):
            self.logger.error(f"Current results not a list in SEO validation: {type(current_results)}")
            current_results = []

        # Create page lookups with improved error handling
        baseline_pages = {}
        current_pages = {}
        
        try:
            for page in baseline_results:
                if isinstance(page, dict):
                    try:
                        url = page.get('url')
                        if url:
                            baseline_pages[url] = page
                    except Exception as e:
                        self.logger.warning(f"Error processing baseline page in SEO validation: {e}")
                        continue
                        
            for page in current_results:
                if isinstance(page, dict):
                    try:
                        url = page.get('url')
                        if url:
                            current_pages[url] = page
                    except Exception as e:
                        self.logger.warning(f"Error processing current page in SEO validation: {e}")
                        continue
                        
        except Exception as e:
            self.logger.error(f"Error creating page lookups in SEO validation: {e}")
            return issues

        # Get SEO elements data
        baseline_seo = baseline_data.get('seo_elements', {})
        current_seo = current_data.get('seo_elements', {})
        
        # Validate page titles
        issues.extend(self._validate_page_titles(baseline_pages, current_pages, baseline_seo, current_seo))
        
        # Validate meta descriptions
        issues.extend(self._validate_meta_descriptions(baseline_pages, current_pages, baseline_seo, current_seo))
        
        # Validate H1 tags
        issues.extend(self._validate_h1_tags(baseline_pages, current_pages, baseline_seo, current_seo))
        
        # Validate canonical tags
        issues.extend(self._validate_canonical_tags(baseline_pages, current_pages))
        
        # Validate meta robots
        issues.extend(self._validate_meta_robots(baseline_pages, current_pages))
        
        return issues
    
    def _validate_page_titles(self, baseline_pages: Dict[str, Any], current_pages: Dict[str, Any],
                             baseline_seo: Dict[str, Any], current_seo: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate page title changes"""
        issues = []
        
        # Check for title changes on existing pages
        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        
        for url in common_urls:
            baseline_title = baseline_pages[url].get('title', '').strip()
            current_title = current_pages[url].get('title', '').strip()
            
            if baseline_title != current_title:
                # Detect the type of change
                change_type = self._detect_change_type(baseline_title, current_title, 'title_change')

                # Determine severity based on change type
                severity = 'medium'
                if not current_title and baseline_title:
                    severity = 'high'  # Title removed
                elif not baseline_title and current_title:
                    severity = 'low'   # Title added
                elif change_type in ['capitalization', 'spacing', 'punctuation']:
                    severity = 'low'   # Minor formatting changes
                elif change_type in ['major_content']:
                    severity = 'high'  # Significant content changes

                issues.append(ValidationIssue(
                    severity=severity,
                    category='seo',
                    issue_type='title_change',
                    url=url,
                    description=f"Page title changed",
                    baseline_value=baseline_title,
                    current_value=current_title,
                    recommendation="Review title change to ensure it maintains SEO value and user clarity.",
                    change_type=change_type
                ))
        
        # Check for missing titles in current data
        current_titles = current_seo.get('page_titles', {})
        missing_titles = current_titles.get('missing_titles', [])
        
        for url in missing_titles:
            if url in baseline_pages and baseline_pages[url].get('title'):
                issues.append(ValidationIssue(
                    severity='high',
                    category='seo',
                    issue_type='missing_title',
                    url=url,
                    description="Page title is missing after migration",
                    baseline_value=baseline_pages[url].get('title', ''),
                    current_value='',
                    recommendation="Add a descriptive, unique title tag to this page."
                ))
        
        # Check for NEW duplicate titles (only report if duplicates didn't exist in baseline)
        baseline_duplicate_titles = baseline_seo.get('page_titles', {}).get('duplicate_titles', [])
        current_duplicate_titles = current_seo.get('page_titles', {}).get('duplicate_titles', [])
        
        # Create sets of baseline duplicate title groups for comparison
        baseline_duplicate_sets = set()
        for duplicate in baseline_duplicate_titles:
            if len(duplicate.get('urls', [])) > 1:
                url_set = frozenset(duplicate['urls'])
                baseline_duplicate_sets.add((duplicate['title'], url_set))
        
        # Only report current duplicates that are NEW (didn't exist in baseline)
        for duplicate in current_duplicate_titles:
            if len(duplicate.get('urls', [])) > 1:
                current_url_set = frozenset(duplicate['urls'])
                current_duplicate = (duplicate['title'], current_url_set)
                
                # Only report if this exact duplicate group didn't exist in baseline
                if current_duplicate not in baseline_duplicate_sets:
                    for url in duplicate['urls'][:3]:  # Limit to first 3 URLs
                        issues.append(ValidationIssue(
                            severity='medium',
                            category='seo',
                            issue_type='new_duplicate_title',
                            url=url,
                            description=f"New duplicate title found: '{duplicate['title']}'",
                            baseline_value='unique',
                            current_value=duplicate['title'],
                            recommendation="Create unique, descriptive titles for each page to improve SEO."
                        ))
        
        return issues
    
    def _validate_meta_descriptions(self, baseline_pages: Dict[str, Any], current_pages: Dict[str, Any],
                                   baseline_seo: Dict[str, Any], current_seo: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate meta description changes"""
        issues = []
        
        # Check for meta description changes on existing pages
        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        
        for url in common_urls:
            baseline_desc = baseline_pages[url].get('meta_description', '').strip()
            current_desc = current_pages[url].get('meta_description', '').strip()
            
            if baseline_desc != current_desc:
                # Detect the type of change
                change_type = self._detect_change_type(baseline_desc, current_desc, 'meta_description_change')

                severity = 'low'
                if not current_desc and baseline_desc:
                    severity = 'medium'  # Description removed

                issues.append(ValidationIssue(
                    severity=severity,
                    category='seo',
                    issue_type='meta_description_change',
                    url=url,
                    description="Meta description changed",
                    baseline_value=baseline_desc,
                    current_value=current_desc,
                    recommendation="Review meta description change to ensure it maintains click-through appeal.",
                    change_type=change_type
                ))
        
        # Check for missing meta descriptions
        current_meta = current_seo.get('meta_descriptions', {})
        missing_descriptions = current_meta.get('missing_descriptions', [])
        
        for url in missing_descriptions:
            if url in baseline_pages and baseline_pages[url].get('meta_description'):
                issues.append(ValidationIssue(
                    severity='medium',
                    category='seo',
                    issue_type='missing_meta_description',
                    url=url,
                    description="Meta description is missing after migration",
                    baseline_value=baseline_pages[url].get('meta_description', ''),
                    current_value='',
                    recommendation="Add a compelling meta description (120-160 characters) to improve click-through rates."
                ))
        
        # Check for NEW duplicate meta descriptions (only report if duplicates didn't exist in baseline)
        baseline_meta = baseline_seo.get('meta_descriptions', {})
        baseline_duplicate_descriptions = baseline_meta.get('duplicate_descriptions', [])
        current_duplicate_descriptions = current_meta.get('duplicate_descriptions', [])
        
        # Create sets of baseline duplicate description groups for comparison
        baseline_duplicate_desc_sets = set()
        for duplicate in baseline_duplicate_descriptions:
            if len(duplicate.get('urls', [])) > 1:
                url_set = frozenset(duplicate['urls'])
                desc_hash = hash(duplicate['description'][:100])  # Use hash for comparison
                baseline_duplicate_desc_sets.add((desc_hash, url_set))
        
        # Only report current duplicates that are NEW (didn't exist in baseline)
        for duplicate in current_duplicate_descriptions:
            if len(duplicate.get('urls', [])) > 1:
                current_url_set = frozenset(duplicate['urls'])
                desc_hash = hash(duplicate['description'][:100])
                current_duplicate = (desc_hash, current_url_set)
                
                # Only report if this exact duplicate group didn't exist in baseline
                if current_duplicate not in baseline_duplicate_desc_sets:
                    for url in duplicate['urls'][:3]:  # Limit to first 3 URLs
                        issues.append(ValidationIssue(
                            severity='low',
                            category='seo',
                            issue_type='new_duplicate_meta_description',
                            url=url,
                            description=f"New duplicate meta description found",
                            baseline_value='unique',
                            current_value=duplicate['description'][:100] + "...",
                            recommendation="Create unique meta descriptions for each page to improve search result diversity."
                        ))
        
        return issues
    
    def _validate_h1_tags(self, baseline_pages: Dict[str, Any], current_pages: Dict[str, Any],
                         baseline_seo: Dict[str, Any], current_seo: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate H1 tag changes"""
        issues = []
        
        # Check for H1 changes on existing pages
        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        
        for url in common_urls:
            baseline_h1 = baseline_pages[url].get('h1', '').strip()
            current_h1 = current_pages[url].get('h1', '').strip()
            
            if baseline_h1 != current_h1:
                severity = 'medium'
                if not current_h1 and baseline_h1:
                    severity = 'high'  # H1 removed
                
                issues.append(ValidationIssue(
                    severity=severity,
                    category='seo',
                    issue_type='h1_change',
                    url=url,
                    description="H1 tag changed",
                    baseline_value=baseline_h1,
                    current_value=current_h1,
                    recommendation="Review H1 change to ensure it maintains page topic clarity and SEO value."
                ))
        
        # Check for missing H1 tags
        current_h1_data = current_seo.get('h1_tags', {})
        missing_h1 = current_h1_data.get('missing_h1', [])
        
        for url in missing_h1:
            if url in baseline_pages and baseline_pages[url].get('h1'):
                issues.append(ValidationIssue(
                    severity='high',
                    category='seo',
                    issue_type='missing_h1',
                    url=url,
                    description="H1 tag is missing after migration",
                    baseline_value=baseline_pages[url].get('h1', ''),
                    current_value='',
                    recommendation="Add a descriptive H1 tag that clearly indicates the page's main topic."
                ))
        
        # Check for NEW multiple H1 tags (only report if the H1 count changed)
        baseline_h1_data = baseline_seo.get('h1_tags', {})
        baseline_multiple_h1 = baseline_h1_data.get('multiple_h1', [])
        current_multiple_h1 = current_h1_data.get('multiple_h1', [])
        
        # Create lookup for baseline H1 counts
        baseline_h1_counts = {entry['url']: entry.get('h1_count', 0) for entry in baseline_multiple_h1}
        
        # Only report if H1 count changed (increased from baseline)
        for entry in current_multiple_h1:
            if entry.get('h1_count', 0) > 1:
                current_url = entry['url']
                current_count = entry['h1_count']
                baseline_count = baseline_h1_counts.get(current_url, 1)  # Default to 1 if not found
                
                # Only report if H1 count changed
                if current_count != baseline_count:
                    issues.append(ValidationIssue(
                        severity='medium',
                        category='seo',
                        issue_type='h1_count_change',
                        url=current_url,
                        description=f"H1 tag count changed: {baseline_count} → {current_count} tags",
                        baseline_value=baseline_count,
                        current_value=current_count,
                        recommendation="Use only one H1 tag per page for better SEO structure."
                    ))
        
        return issues
    
    def _validate_canonical_tags(self, baseline_pages: Dict[str, Any], 
                                current_pages: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate canonical tag changes"""
        issues = []
        
        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        
        for url in common_urls:
            baseline_canonical = baseline_pages[url].get('canonical', '').strip()
            current_canonical = current_pages[url].get('canonical', '').strip()
            
            if baseline_canonical != current_canonical:
                severity = 'medium'
                
                # Check if canonical was removed
                if baseline_canonical and not current_canonical:
                    severity = 'high'
                
                # Check if canonical points to different URL
                if baseline_canonical and current_canonical and baseline_canonical != current_canonical:
                    severity = 'high'
                
                issues.append(ValidationIssue(
                    severity=severity,
                    category='technical',
                    issue_type='canonical_change',
                    url=url,
                    description="Canonical URL changed",
                    baseline_value=baseline_canonical,
                    current_value=current_canonical,
                    recommendation="Verify canonical URL change is intentional and points to the correct version of the page."
                ))
        
        return issues
    
    def _validate_meta_robots(self, baseline_pages: Dict[str, Any], 
                             current_pages: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate meta robots tag changes"""
        issues = []
        
        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        
        for url in common_urls:
            baseline_robots = baseline_pages[url].get('meta_robots', '').strip().lower()
            current_robots = current_pages[url].get('meta_robots', '').strip().lower()
            
            if baseline_robots != current_robots:
                severity = 'medium'
                
                # Check for indexability changes
                baseline_noindex = 'noindex' in baseline_robots
                current_noindex = 'noindex' in current_robots
                
                if baseline_noindex != current_noindex:
                    severity = 'high'
                    description = f"Indexability changed: {'noindex' if current_noindex else 'index'}"
                else:
                    description = "Meta robots directive changed"
                
                issues.append(ValidationIssue(
                    severity=severity,
                    category='technical',
                    issue_type='meta_robots_change',
                    url=url,
                    description=description,
                    baseline_value=baseline_robots,
                    current_value=current_robots,
                    recommendation="Review meta robots change to ensure it aligns with SEO strategy."
                ))
        
        return issues
    
    def _validate_technical_seo(self, baseline_data: Dict[str, Any], 
                               current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate technical SEO aspects"""
        issues = []
        
        # Validate response times
        issues.extend(self._validate_response_times(baseline_data, current_data))
        
        # Validate page sizes
        issues.extend(self._validate_page_sizes(baseline_data, current_data))
        
        # Validate indexability
        issues.extend(self._validate_indexability(baseline_data, current_data))
        
        return issues
    
    def _validate_response_times(self, baseline_data: Dict[str, Any], 
                                current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate page response time changes"""
        issues = []
        
        baseline_pages = {page['url']: page for page in baseline_data.get('pages', [])}
        current_pages = {page['url']: page for page in current_data.get('pages', [])}
        
        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        slow_pages = []
        
        for url in common_urls:
            baseline_time = baseline_pages[url].get('response_time', 0)
            current_time = current_pages[url].get('response_time', 0)
            
            # Check for significant response time increases
            if baseline_time > 0 and current_time > baseline_time * 2:
                issues.append(ValidationIssue(
                    severity='medium',
                    category='technical',
                    issue_type='response_time_increase',
                    url=url,
                    description=f"Response time increased significantly: {baseline_time}ms → {current_time}ms",
                    baseline_value=baseline_time,
                    current_value=current_time,
                    recommendation="Investigate performance degradation and optimize page loading speed."
                ))
            
            # Track slow pages
            if current_time > self.thresholds.get('max_response_time', 3000):
                slow_pages.append((url, current_time))
        
        # Report on slow pages
        if slow_pages:
            for url, response_time in slow_pages[:10]:  # Limit to top 10
                issues.append(ValidationIssue(
                    severity='medium',
                    category='technical',
                    issue_type='slow_response_time',
                    url=url,
                    description=f"Slow response time: {response_time}ms",
                    current_value=response_time,
                    recommendation="Optimize page performance to improve user experience and SEO."
                ))
        
        return issues
    
    def _validate_page_sizes(self, baseline_data: Dict[str, Any], 
                            current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate page size changes"""
        issues = []
        
        baseline_pages = {page['url']: page for page in baseline_data.get('pages', [])}
        current_pages = {page['url']: page for page in current_data.get('pages', [])}
        
        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        
        for url in common_urls:
            baseline_size = baseline_pages[url].get('size', 0)
            current_size = current_pages[url].get('size', 0)
            
            # Check for significant size increases
            if baseline_size > 0 and current_size > baseline_size * 2:
                issues.append(ValidationIssue(
                    severity='low',
                    category='technical',
                    issue_type='page_size_increase',
                    url=url,
                    description=f"Page size increased significantly: {baseline_size} → {current_size} bytes",
                    baseline_value=baseline_size,
                    current_value=current_size,
                    recommendation="Review page content and optimize resources to reduce page size."
                ))
        
        return issues
    
    def _validate_indexability(self, baseline_data: Dict[str, Any], 
                              current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate indexability changes"""
        issues = []
        
        baseline_pages = {page['url']: page for page in baseline_data.get('pages', [])}
        current_pages = {page['url']: page for page in current_data.get('pages', [])}
        
        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        
        for url in common_urls:
            baseline_indexable = baseline_pages[url].get('indexability', '').lower()
            current_indexable = current_pages[url].get('indexability', '').lower()
            
            if baseline_indexable != current_indexable:
                severity = 'high' if 'indexable' in baseline_indexable and 'non-indexable' in current_indexable else 'medium'
                
                issues.append(ValidationIssue(
                    severity=severity,
                    category='technical',
                    issue_type='indexability_change',
                    url=url,
                    description=f"Indexability changed: {baseline_indexable} → {current_indexable}",
                    baseline_value=baseline_indexable,
                    current_value=current_indexable,
                    recommendation="Review indexability change to ensure it aligns with SEO strategy."
                ))
        
        return issues
    
    def _validate_content_changes(self, baseline_data: Dict[str, Any], 
                                 current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate content-related changes"""
        issues = []
        
        baseline_pages = {page['url']: page for page in baseline_data.get('pages', [])}
        current_pages = {page['url']: page for page in current_data.get('pages', [])}
        
        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        
        for url in common_urls:
            baseline_word_count = baseline_pages[url].get('word_count', 0)
            current_word_count = current_pages[url].get('word_count', 0)
            
            # Check for significant content changes
            if baseline_word_count > 0:
                change_percentage = abs(current_word_count - baseline_word_count) / baseline_word_count * 100
                
                if change_percentage > self.thresholds.get('max_content_change', 50):
                    severity = 'high' if change_percentage > 80 else 'medium'
                    
                    issues.append(ValidationIssue(
                        severity=severity,
                        category='content',
                        issue_type='content_change',
                        url=url,
                        description=f"Significant content change: {baseline_word_count} → {current_word_count} words ({change_percentage:.1f}% change)",
                        baseline_value=baseline_word_count,
                        current_value=current_word_count,
                        recommendation="Review content changes to ensure they maintain SEO value and user relevance."
                    ))
        
        return issues
    
    def _validate_response_codes(self, baseline_data: Dict[str, Any],
                                current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate HTTP response code changes and redirect modifications"""
        issues = []

        # Get results from both datasets with proper error handling
        baseline_results = baseline_data.get('results', [])
        current_results = current_data.get('results', [])

        if not isinstance(baseline_results, list):
            self.logger.error("Baseline results is not a list in response code validation")
            return issues

        if not isinstance(current_results, list):
            self.logger.error("Current results is not a list in response code validation")
            return issues

        # Create URL-based lookups with improved error handling
        try:
            baseline_pages = {}
            for page in baseline_results:
                if isinstance(page, dict):
                    try:
                        url = page.get('url')
                        if url:
                            baseline_pages[url] = page
                    except Exception as e:
                        self.logger.warning(f"Error processing baseline page for lookup: {e}")
                        continue
                        
            current_pages = {}
            for page in current_results:
                if isinstance(page, dict):
                    try:
                        url = page.get('url')
                        if url:
                            current_pages[url] = page
                    except Exception as e:
                        self.logger.warning(f"Error processing current page for lookup: {e}")
                        continue
                        
        except Exception as e:
            self.logger.error(f"Error creating page lookups in response code validation: {e}")
            return issues

        common_urls = set(baseline_pages.keys()) & set(current_pages.keys())
        
        for url in common_urls:
            baseline_code = baseline_pages[url].get('status_code', 0)
            current_code = current_pages[url].get('status_code', 0)
            
            if baseline_code != current_code:
                severity = self._get_response_code_severity(baseline_code, current_code)
                
                issues.append(ValidationIssue(
                    severity=severity,
                    category='technical',
                    issue_type='response_code_change',
                    url=url,
                    description=f"Response code changed: {baseline_code} → {current_code}",
                    baseline_value=baseline_code,
                    current_value=current_code,
                    recommendation=self._get_response_code_recommendation(baseline_code, current_code)
                ))
        
        # Check current error pages
        current_response_codes = current_data.get('response_codes', {})
        error_pages = current_response_codes.get('error_pages', [])
        
        for error_page in error_pages:
            issues.append(ValidationIssue(
                severity='high' if error_page['status_code'] >= 500 else 'medium',
                category='technical',
                issue_type='error_page',
                url=error_page['url'],
                description=f"Error page found: HTTP {error_page['status_code']}",
                current_value=error_page['status_code'],
                recommendation="Fix the error or implement proper redirect if the page has moved."
            ))
        
        return issues
    
    def _get_response_code_severity(self, baseline_code: int, current_code: int) -> str:
        """Determine severity of response code change"""
        if baseline_code == 200 and current_code >= 400:
            return 'critical'
        elif baseline_code == 200 and 300 <= current_code < 400:
            return 'high'
        elif current_code >= 500:
            return 'critical'
        elif current_code >= 400:
            return 'high'
        else:
            return 'medium'
    
    def _get_response_code_recommendation(self, baseline_code: int, current_code: int) -> str:
        """Get recommendation for response code change"""
        if baseline_code == 200 and current_code == 404:
            return "Page not found. Check if URL structure changed or implement redirect."
        elif baseline_code == 200 and current_code == 301:
            return "Permanent redirect detected. Verify redirect target is correct."
        elif baseline_code == 200 and current_code == 302:
            return "Temporary redirect detected. Consider using 301 if redirect is permanent."
        elif current_code >= 500:
            return "Server error detected. Check server configuration and fix immediately."
        else:
            return "Review response code change and ensure it's intentional."
    
    def _validate_media_elements(self, baseline_data: Dict[str, Any], 
                                current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate image and media element changes"""
        issues = []
        
        # Extract images from all pages in the crawl results
        baseline_results = baseline_data.get('results', []) or baseline_data.get('pages', [])
        current_results = current_data.get('results', []) or current_data.get('pages', [])

        baseline_images = []
        current_images = []

        # Collect all images from all pages
        for page in baseline_results:
            if isinstance(page, dict) and 'images' in page:
                baseline_images.extend(page['images'])

        for page in current_results:
            if isinstance(page, dict) and 'images' in page:
                current_images.extend(page['images'])
        
        # Create URL-based lookups (images use 'src' key, not 'url')
        baseline_image_urls = {img.get('src', img.get('url', '')) for img in baseline_images if isinstance(img, dict)}
        current_image_urls = {img.get('src', img.get('url', '')) for img in current_images if isinstance(img, dict)}

        # Remove empty URLs and data URLs that aren't real image URLs
        baseline_image_urls = {url for url in baseline_image_urls if url and not url.startswith('data:')}
        current_image_urls = {url for url in current_image_urls if url and not url.startswith('data:')}
        
        # Check for missing images
        missing_images = baseline_image_urls - current_image_urls
        for img_url in list(missing_images)[:20]:  # Limit to first 20
            issues.append(ValidationIssue(
                severity='medium',
                category='technical',
                issue_type='missing_image',
                url=img_url,
                description="Image missing after migration",
                baseline_value='exists',
                current_value='missing',
                recommendation="Check if image was moved or deleted. Update references or restore image."
            ))
        
        # Check for alt text changes (only report if there was a change, not existing missing alt text)
        baseline_images_dict = {img.get('src', img.get('url', '')): img for img in baseline_images if isinstance(img, dict) and (img.get('src') or img.get('url'))}
        current_images_dict = {img.get('src', img.get('url', '')): img for img in current_images if isinstance(img, dict) and (img.get('src') or img.get('url'))}
        
        common_images = set(baseline_images_dict.keys()) & set(current_images_dict.keys())
        
        for img_url in common_images:
            baseline_alt = baseline_images_dict[img_url].get('alt_text', '').strip()
            current_alt = current_images_dict[img_url].get('alt_text', '').strip()
            
            # Only report if alt text actually changed
            if baseline_alt != current_alt:
                issues.append(ValidationIssue(
                    severity='low',
                    category='seo',
                    issue_type='alt_text_change',
                    url=img_url,
                    description="Image alt text changed",
                    baseline_value=baseline_alt if baseline_alt else 'N/A',
                    current_value=current_alt if current_alt else 'N/A',
                    recommendation="Review alt text change to ensure it maintains accessibility and SEO value."
                ))
        
        return issues
    
    def _validate_schema_markup(self, baseline_data: Dict[str, Any], 
                               current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate schema markup changes"""
        issues = []
        
        baseline_schema = baseline_data.get('seo_elements', {}).get('schema_markup', [])
        current_schema = current_data.get('seo_elements', {}).get('schema_markup', [])
        
        # Create URL-based lookups
        baseline_schema_dict = {item['url']: item for item in baseline_schema}
        current_schema_dict = {item['url']: item for item in current_schema}
        
        # Check for schema markup changes
        common_urls = set(baseline_schema_dict.keys()) & set(current_schema_dict.keys())
        
        for url in common_urls:
            baseline_types = baseline_schema_dict[url].get('schema_type', '')
            current_types = current_schema_dict[url].get('schema_type', '')
            
            if baseline_types != current_types:
                issues.append(ValidationIssue(
                    severity='medium',
                    category='seo',
                    issue_type='schema_change',
                    url=url,
                    description="Schema markup changed",
                    baseline_value=baseline_types,
                    current_value=current_types,
                    recommendation="Review schema markup changes to ensure they're appropriate for the content."
                ))
        
        # Check for removed schema markup
        removed_schema_urls = set(baseline_schema_dict.keys()) - set(current_schema_dict.keys())
        for url in removed_schema_urls:
            issues.append(ValidationIssue(
                severity='medium',
                category='seo',
                issue_type='schema_removed',
                url=url,
                description="Schema markup removed",
                baseline_value=baseline_schema_dict[url].get('schema_type', ''),
                current_value='',
                recommendation="Consider restoring schema markup if it was providing SEO value."
            ))
        
        return issues
    
    def _calculate_validation_summary(self, validation_results: Dict[str, Any]):
        """Calculate summary statistics for validation results"""
        issues = validation_results['issues']
        summary = validation_results['summary']

        # Count issues by severity
        for issue in issues:
            # Handle both ValidationIssue objects and dictionaries
            if isinstance(issue, ValidationIssue):
                severity = issue.severity
                category = issue.category
            else:
                severity = issue.get('severity', 'unknown')
                category = issue.get('category', 'unknown')

            summary[f'{severity}_issues'] += 1
            summary['total_issues'] += 1
            summary['categories'][category] += 1

        # Calculate statistics - handle both object and dict formats for URLs
        affected_urls = set()
        for issue in issues:
            if isinstance(issue, ValidationIssue):
                if issue.url:  # Only add non-empty URLs
                    affected_urls.add(issue.url)
            else:
                url = issue.get('url', '')
                if url:  # Only add non-empty URLs
                    affected_urls.add(url)

        validation_results['statistics'] = {
            'total_issues': summary['total_issues'],
            'issues_by_severity': {
                'critical': summary['critical_issues'],
                'high': summary['high_issues'],
                'medium': summary['medium_issues'],
                'low': summary['low_issues']
            },
            'issues_by_category': dict(summary['categories']),
            'most_common_issues': self._get_most_common_issues(issues),
            'affected_urls_count': len(affected_urls)
        }
    
    def _get_most_common_issues(self, issues: List[ValidationIssue]) -> List[Dict[str, Any]]:
        """Get most common issue types"""
        issue_counts = defaultdict(int)

        for issue in issues:
            # Handle both ValidationIssue objects and dictionaries
            if isinstance(issue, ValidationIssue):
                issue_type = issue.issue_type
            else:
                issue_type = issue.get('issue_type', 'unknown')

            issue_counts[issue_type] += 1

        # Sort by count and return top 10
        sorted_issues = sorted(issue_counts.items(), key=lambda x: x[1], reverse=True)

        return [
            {'issue_type': issue_type, 'count': count}
            for issue_type, count in sorted_issues[:10]
        ]
    
    def _generate_recommendations(self, validation_results: Dict[str, Any]) -> List[str]:
        """Generate high-level recommendations based on validation results"""
        recommendations = []
        summary = validation_results['summary']
        
        if summary['critical_issues'] > 0:
            recommendations.append(f"🚨 URGENT: Address {summary['critical_issues']} critical issues immediately to prevent SEO damage.")
        
        if summary['high_issues'] > 0:
            recommendations.append(f"⚠️ HIGH PRIORITY: Fix {summary['high_issues']} high-priority issues to maintain SEO performance.")
        
        if summary['categories']['structure'] > 10:
            recommendations.append("🏗️ STRUCTURE: Significant site structure changes detected. Review URL architecture and implement proper redirects.")
        
        if summary['categories']['seo'] > 20:
            recommendations.append("🎯 SEO: Multiple SEO element changes found. Audit meta tags, titles, and content for consistency.")
        
        if summary['categories']['technical'] > 15:
            recommendations.append("⚙️ TECHNICAL: Technical issues detected. Review server configuration, response codes, and performance.")
        
        # Add specific recommendations based on issue patterns
        issues = validation_results['issues']
        missing_pages = sum(1 for issue in issues if issue.issue_type == 'missing_page')
        if missing_pages > 5:
            recommendations.append(f"📄 PAGES: {missing_pages} pages are missing. Implement redirects or restore important content.")
        
        response_code_issues = sum(1 for issue in issues if 'response_code' in issue.issue_type)
        if response_code_issues > 10:
            recommendations.append(f"🔗 REDIRECTS: {response_code_issues} response code issues found. Review redirect implementation.")
        
        return recommendations

    def _detect_sitemap_naming_changes(self, baseline_sitemaps: set, current_sitemaps: set) -> List[ValidationIssue]:
        """Detect sitemap file naming pattern changes (e.g., RankMath to SEOPress migration)"""
        issues = []

        # Extract actual sitemap file URLs (not content URLs)
        import re

        def extract_sitemap_files(sitemap_set):
            """Extract actual sitemap file URLs from the set"""
            sitemap_files = set()
            for url in sitemap_set:
                # Look for actual sitemap files (ending in .xml and containing 'sitemap')
                if url.endswith('.xml') and 'sitemap' in url.lower():
                    # Extract just the filename part for comparison
                    filename = url.split('/')[-1]
                    sitemap_files.add((url, filename))
            return sitemap_files

        baseline_files = extract_sitemap_files(baseline_sitemaps)
        current_files = extract_sitemap_files(current_sitemaps)

        baseline_filenames = {filename for _, filename in baseline_files}
        current_filenames = {filename for _, filename in current_files}

        # Create mappings for analysis
        baseline_file_map = {filename: url for url, filename in baseline_files}
        current_file_map = {filename: url for url, filename in current_files}

        # Detect common SEO plugin sitemap naming changes
        # Pattern 1: RankMath to SEOPress: post-sitemap.xml → post-sitemap1.xml
        # Pattern 2: Other plugins: similar numeric suffix patterns
        # Pattern 3: Complete renames: post-sitemap.xml → posts.xml

        potential_renames = []

        for baseline_filename in baseline_filenames:
            if baseline_filename not in current_filenames:
                base_name = baseline_filename.replace('.xml', '')

                # Pattern 1: Check for number suffix (RankMath → SEOPress pattern)
                potential_new_name = f"{base_name}1.xml"
                if potential_new_name in current_filenames:
                    potential_renames.append({
                        'old_filename': baseline_filename,
                        'new_filename': potential_new_name,
                        'old_url': baseline_file_map[baseline_filename],
                        'new_url': current_file_map[potential_new_name],
                        'pattern_type': 'numeric_suffix'
                    })
                    continue

                # Pattern 2: Check for other common transformations
                # post-sitemap.xml → posts.xml, page-sitemap.xml → pages.xml
                common_transforms = {
                    'post-sitemap': 'posts',
                    'page-sitemap': 'pages',
                    'category-sitemap': 'categories',
                    'tag-sitemap': 'tags'
                }

                for old_pattern, new_pattern in common_transforms.items():
                    if old_pattern in base_name.lower():
                        potential_new_name = f"{new_pattern}.xml"
                        if potential_new_name in current_filenames:
                            potential_renames.append({
                                'old_filename': baseline_filename,
                                'new_filename': potential_new_name,
                                'old_url': baseline_file_map[baseline_filename],
                                'new_url': current_file_map[potential_new_name],
                                'pattern_type': 'name_transform'
                            })
                            break

        # Report the naming changes
        for rename in potential_renames:
            # Detect the specific type of change
            change_type = self._detect_change_type(rename['old_filename'], rename['new_filename'], 'sitemap_file_renamed')

            # Adjust description and recommendation based on pattern type
            if rename.get('pattern_type') == 'numeric_suffix':
                if change_type == 'plugin_migration':
                    description = f"🔄 RankMath to SEOPress migration detected: {rename['old_filename']} → {rename['new_filename']}"
                    recommendation = "RankMath to SEOPress plugin migration detected. Verify new sitemap files are working correctly. Update robots.txt if it references specific sitemap files. Set up 301 redirects from old sitemap URLs to maintain search engine access."
                    severity = 'medium'
                else:
                    description = f"Sitemap file renamed with numeric suffix: {rename['old_filename']} → {rename['new_filename']}"
                    recommendation = "Sitemap file has numeric suffix added. Verify this change is intentional and update any hardcoded references."
                    severity = 'low'

            elif rename.get('pattern_type') == 'name_transform':
                description = f"🔄 Sitemap naming convention changed: {rename['old_filename']} → {rename['new_filename']}"
                recommendation = "Sitemap naming convention has changed, likely due to plugin migration. Verify new sitemap structure and update robots.txt if needed. Consider redirecting old sitemap URLs."
                severity = 'medium'
                change_type = 'plugin_migration'

            else:
                description = f"Sitemap file renamed during migration: {rename['old_filename']} → {rename['new_filename']}"
                recommendation = "Verify sitemap file naming change is intentional. Update any hardcoded references and ensure search engines can find the new sitemap files."
                severity = 'medium'

            issues.append(ValidationIssue(
                severity=severity,
                category='sitemap',
                issue_type='sitemap_file_renamed',
                url=rename['old_url'],
                description=description,
                baseline_value=rename['old_filename'],
                current_value=rename['new_filename'],
                recommendation=recommendation,
                change_type=change_type
            ))

        return issues

    def _validate_sitemap_changes(self, baseline_data: Dict[str, Any],
                                 current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate changes in sitemap configuration and content"""
        issues = []

        try:
            # Extract sitemap data from both baseline and current crawl results
            baseline_sitemaps = self._extract_sitemap_data(baseline_data)
            current_sitemaps = self._extract_sitemap_data(current_data)

            self.logger.debug(f"Baseline sitemaps: {len(baseline_sitemaps)} unique URLs")
            self.logger.debug(f"Current sitemaps: {len(current_sitemaps)} unique URLs")

            # NEW: Detect sitemap file naming changes (RankMath to SEOPress migration patterns)
            naming_changes = self._detect_sitemap_naming_changes(baseline_sitemaps, current_sitemaps)
            issues.extend(naming_changes)

            # Check for completely missing sitemaps
            if baseline_sitemaps and not current_sitemaps:
                issues.append(ValidationIssue(
                    severity='critical',
                    category='sitemap',
                    issue_type='sitemap_missing',
                    url='sitemap.xml',
                    description="Sitemap completely missing after migration",
                    baseline_value=f"{len(baseline_sitemaps)} URLs in sitemap",
                    current_value="No sitemap found",
                    recommendation="Ensure sitemap.xml is properly generated and accessible after migration. Check sitemap plugin configuration."
                ))

            # Check for new sitemap (could be good or indicate configuration changes)
            elif not baseline_sitemaps and current_sitemaps:
                issues.append(ValidationIssue(
                    severity='medium',
                    category='sitemap',
                    issue_type='sitemap_added',
                    url='sitemap.xml',
                    description="New sitemap detected after migration",
                    baseline_value="No sitemap found",
                    current_value=f"{len(current_sitemaps)} URLs in sitemap",
                    recommendation="Verify that the new sitemap includes all important pages and is properly configured."
                ))

            # Compare sitemap contents if both exist
            elif baseline_sitemaps and current_sitemaps:
                # Find URLs missing from current sitemap
                missing_urls = baseline_sitemaps - current_sitemaps
                for missing_url in missing_urls:
                    issues.append(ValidationIssue(
                        severity='high',
                        category='sitemap',
                        issue_type='sitemap_url_removed',
                        url=missing_url,
                        description=f"Page removed from sitemap after migration",
                        baseline_value="Present in sitemap",
                        current_value="Missing from sitemap",
                        recommendation="Verify if page removal was intentional. If page still exists, ensure it's included in sitemap."
                    ))

                # Find URLs added to current sitemap
                added_urls = current_sitemaps - baseline_sitemaps
                for added_url in added_urls:
                    # This could be positive (new content) or indicate structural changes
                    severity = 'low' if 'author' in added_url.lower() or 'category' in added_url.lower() else 'medium'
                    issues.append(ValidationIssue(
                        severity=severity,
                        category='sitemap',
                        issue_type='sitemap_url_added',
                        url=added_url,
                        description=f"New page added to sitemap after migration",
                        baseline_value="Not in sitemap",
                        current_value="Present in sitemap",
                        recommendation="Verify that new pages are intentional and properly optimized for SEO."
                    ))

                # Check for significant sitemap size changes
                size_change_pct = ((len(current_sitemaps) - len(baseline_sitemaps)) / max(len(baseline_sitemaps), 1)) * 100
                if abs(size_change_pct) > 10:  # More than 10% change
                    severity = 'high' if abs(size_change_pct) > 50 else 'medium'
                    issues.append(ValidationIssue(
                        severity=severity,
                        category='sitemap',
                        issue_type='sitemap_size_change',
                        url='sitemap.xml',
                        description=f"Significant sitemap size change: {size_change_pct:+.1f}%",
                        baseline_value=f"{len(baseline_sitemaps)} URLs",
                        current_value=f"{len(current_sitemaps)} URLs",
                        recommendation="Review sitemap changes to ensure all important pages are included and no critical pages were accidentally removed."
                    ))

        except Exception as e:
            self.logger.error(f"Error validating sitemap changes: {e}")
            issues.append(ValidationIssue(
                severity='medium',
                category='sitemap',
                issue_type='sitemap_validation_error',
                url='sitemap.xml',
                description="Could not validate sitemap changes",
                baseline_value="Unknown",
                current_value="Unknown",
                recommendation="Manually verify sitemap configuration and accessibility."
            ))

        return issues

    def _extract_sitemap_data(self, crawl_data: Dict[str, Any]) -> set:
        """Extract all sitemap URLs from crawl data"""
        sitemap_urls = set()

        try:
            # Check if crawl_data has results
            results = crawl_data.get('results', [])
            if not isinstance(results, list):
                return sitemap_urls

            # Extract sitemap URLs from each page's sitemap_urls field
            for page in results:
                if isinstance(page, dict) and 'sitemap_urls' in page:
                    page_sitemaps = page.get('sitemap_urls', [])
                    if isinstance(page_sitemaps, list):
                        for sitemap_url in page_sitemaps:
                            if isinstance(sitemap_url, str) and sitemap_url:
                                sitemap_urls.add(sitemap_url)

            # Also check for sitemaps discovered during URL discovery phase
            # This would be stored at the crawl_data level
            discovered_sitemaps = crawl_data.get('sitemap_urls', [])
            if isinstance(discovered_sitemaps, list):
                for sitemap_url in discovered_sitemaps:
                    if isinstance(sitemap_url, str) and sitemap_url:
                        sitemap_urls.add(sitemap_url)

            # IMPORTANT: Also extract actual sitemap file URLs that were crawled
            # These are sitemap files that appear as crawled pages in the results
            for page in results:
                if isinstance(page, dict) and 'url' in page:
                    page_url = page.get('url', '')
                    if isinstance(page_url, str) and page_url:
                        # Check if this is a sitemap file URL
                        if (page_url.endswith('.xml') and
                            ('sitemap' in page_url.lower() or 'rss' in page_url.lower())):
                            sitemap_urls.add(page_url)
                            self.logger.debug(f"Found actual sitemap file: {page_url}")

        except Exception as e:
            self.logger.error(f"Error extracting sitemap data: {e}")

        return sitemap_urls

    def _validate_redirect_changes(self, baseline_data: Dict[str, Any],
                                  current_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate redirect and redirect chain changes"""
        issues = []

        try:
            # Extract redirect data from both datasets
            baseline_redirects = self._extract_redirect_data(baseline_data)
            current_redirects = self._extract_redirect_data(current_data)

            self.logger.debug(f"Baseline redirects: {len(baseline_redirects)} pages with redirects")
            self.logger.debug(f"Current redirects: {len(current_redirects)} pages with redirects")

            # Check for redirect changes for each URL
            all_urls = set(baseline_redirects.keys()) | set(current_redirects.keys())

            for url in all_urls:
                baseline_redirect = baseline_redirects.get(url)
                current_redirect = current_redirects.get(url)

                # Case 1: Page had redirect before, but not now (your scenario!)
                if baseline_redirect and not current_redirect:
                    baseline_type = baseline_redirect.get('redirect_type', 'Unknown')
                    baseline_destination = baseline_redirect.get('final_destination', 'Unknown')

                    # Check if this was detected from status code only
                    status_code_detection = baseline_redirect.get('status_code_only', False)
                    detection_note = " (detected from status code)" if status_code_detection else ""

                    issues.append(ValidationIssue(
                        severity='critical',  # Upgraded to critical - missing redirects are serious
                        category='redirects',
                        issue_type='redirect_removed',
                        url=url,
                        description=f"Critical: Redirect removed after migration{detection_note}",
                        baseline_value=f"{baseline_type} → {baseline_destination}",
                        current_value="No redirect (returns 200 - direct access)",
                        recommendation="URGENT: Restore missing redirect to maintain SEO equity and prevent 404 errors. Check redirect import/configuration."
                    ))

                # Case 2: Page didn't have redirect before, but has one now
                elif not baseline_redirect and current_redirect:
                    current_type = current_redirect.get('redirect_type', 'Unknown')
                    current_destination = current_redirect.get('final_destination', 'Unknown')

                    severity = 'medium' if current_type == '301' else 'high'
                    issues.append(ValidationIssue(
                        severity=severity,
                        category='redirects',
                        issue_type='redirect_added',
                        url=url,
                        description=f"New redirect added after migration",
                        baseline_value="No redirect (direct access)",
                        current_value=f"{current_type} → {current_destination}",
                        recommendation="Verify new redirect is intentional and points to the correct destination."
                    ))

                # Case 3: Redirect existed before and after, but changed
                elif baseline_redirect and current_redirect:
                    baseline_destination = baseline_redirect.get('final_destination', '')
                    current_destination = current_redirect.get('final_destination', '')
                    baseline_type = baseline_redirect.get('redirect_type', '')
                    current_type = current_redirect.get('redirect_type', '')

                    # Check if redirect destination changed
                    if baseline_destination != current_destination:
                        issues.append(ValidationIssue(
                            severity='high',
                            category='redirects',
                            issue_type='redirect_destination_changed',
                            url=url,
                            description=f"Redirect destination changed",
                            baseline_value=f"{baseline_type} → {baseline_destination}",
                            current_value=f"{current_type} → {current_destination}",
                            recommendation="Verify new redirect destination is correct and serves the same content purpose."
                        ))

                    # Check if redirect type changed (301 vs 302, etc.)
                    elif baseline_type != current_type:
                        severity = 'medium' if (baseline_type == '302' and current_type == '301') else 'high'
                        issues.append(ValidationIssue(
                            severity=severity,
                            category='redirects',
                            issue_type='redirect_type_changed',
                            url=url,
                            description=f"Redirect type changed",
                            baseline_value=f"{baseline_type} → {baseline_destination}",
                            current_value=f"{current_type} → {current_destination}",
                            recommendation="Verify redirect type change is appropriate. Use 301 for permanent moves, 302 for temporary."
                        ))

                    # Check for redirect chain length changes
                    baseline_chain_length = baseline_redirect.get('chain_length', 0)
                    current_chain_length = current_redirect.get('chain_length', 0)

                    if baseline_chain_length != current_chain_length:
                        # Longer chains are worse for SEO
                        severity = 'high' if current_chain_length > baseline_chain_length else 'medium'
                        change_desc = "increased" if current_chain_length > baseline_chain_length else "decreased"

                        issues.append(ValidationIssue(
                            severity=severity,
                            category='redirects',
                            issue_type='redirect_chain_length_changed',
                            url=url,
                            description=f"Redirect chain length {change_desc}",
                            baseline_value=f"{baseline_chain_length} redirects in chain",
                            current_value=f"{current_chain_length} redirects in chain",
                            recommendation="Minimize redirect chains for better SEO. Ideally, use direct redirects (chain length 1)."
                        ))

            # Check for redirect loops in current data
            current_results = current_data.get('results', [])
            for page in current_results:
                if isinstance(page, dict):
                    redirect_chain = page.get('redirect_chain', [])
                    if isinstance(redirect_chain, list) and len(redirect_chain) > 1:
                        # Check for redirect loops
                        urls_in_chain = [item.get('url', '') for item in redirect_chain if isinstance(item, dict)]
                        if len(urls_in_chain) != len(set(urls_in_chain)):  # Duplicate URLs = loop
                            issues.append(ValidationIssue(
                                severity='critical',
                                category='redirects',
                                issue_type='redirect_loop',
                                url=page.get('url', 'Unknown'),
                                description="Redirect loop detected",
                                current_value=f"Loop in chain: {' → '.join(urls_in_chain[:3])}...",
                                recommendation="Fix redirect loop immediately. This prevents page access and wastes crawl budget."
                            ))

                        # Check for overly long redirect chains
                        elif len(redirect_chain) > 5:
                            issues.append(ValidationIssue(
                                severity='high',
                                category='redirects',
                                issue_type='long_redirect_chain',
                                url=page.get('url', 'Unknown'),
                                description=f"Very long redirect chain ({len(redirect_chain)} redirects)",
                                current_value=f"{len(redirect_chain)} redirects in chain",
                                recommendation="Reduce redirect chain length. Long chains slow page loading and waste crawl budget."
                            ))

        except Exception as e:
            self.logger.error(f"Error validating redirect changes: {e}")
            issues.append(ValidationIssue(
                severity='medium',
                category='redirects',
                issue_type='redirect_validation_error',
                url='redirect-analysis',
                description="Could not validate redirect changes",
                baseline_value="Unknown",
                current_value="Unknown",
                recommendation="Manually verify redirect configuration and functionality."
            ))

        return issues

    def _extract_redirect_data(self, crawl_data: Dict[str, Any]) -> Dict[str, Dict]:
        """Extract redirect information from crawl data"""
        redirect_data = {}

        try:
            results = crawl_data.get('results', [])
            if not isinstance(results, list):
                return redirect_data

            for page in results:
                if isinstance(page, dict) and 'url' in page:
                    url = page['url']
                    status_code = page.get('status_code', 200)

                    # Check if page has explicit redirect data
                    redirect_url = page.get('redirect_url', '')
                    redirect_type = page.get('redirect_type', 0)
                    redirect_chain = page.get('redirect_chain', [])
                    final_destination = page.get('final_destination', '')

                    # Case 1: Explicit redirect data exists
                    if redirect_url or (isinstance(redirect_chain, list) and len(redirect_chain) > 1):
                        redirect_data[url] = {
                            'redirect_url': redirect_url,
                            'redirect_type': str(redirect_type) if redirect_type else 'Unknown',
                            'redirect_chain': redirect_chain,
                            'chain_length': len(redirect_chain) - 1 if isinstance(redirect_chain, list) else 0,
                            'final_destination': final_destination or redirect_url,
                            'has_redirect': True
                        }

                    # Case 2: Status code indicates redirect (3xx) but no redirect data
                    # This catches cases where redirect info wasn't properly recorded
                    elif 300 <= status_code < 400:
                        self.logger.debug(f"Found redirect status code {status_code} for {url} without redirect data")
                        redirect_data[url] = {
                            'redirect_url': redirect_url or 'Unknown',
                            'redirect_type': str(status_code),
                            'redirect_chain': redirect_chain or [],
                            'chain_length': 1 if not redirect_chain else len(redirect_chain) - 1,
                            'final_destination': final_destination or redirect_url or 'Unknown',
                            'has_redirect': True,
                            'status_code_only': True  # Flag to indicate this was detected by status code
                        }

        except Exception as e:
            self.logger.error(f"Error extracting redirect data: {e}")

        return redirect_data

    def export_validation_results(self, validation_results: Dict[str, Any],
                                 output_path: Path) -> bool:
        """Export validation results to JSON file"""
        try:
            # Convert ValidationIssue objects to dictionaries
            serializable_results = validation_results.copy()
            serializable_results['issues'] = [
                issue.to_dict() if isinstance(issue, ValidationIssue) else issue
                for issue in validation_results['issues']
            ]
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(serializable_results, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Validation results exported to: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error exporting validation results: {e}")
            return False