"""
Crawler Configuration Consistency Checker

This module ensures that baseline and validation crawls use identical configurations
to prevent false positive changes in validation results.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Tuple
from dataclasses import dataclass


@dataclass
class ConsistencyIssue:
    """Represents a configuration consistency issue"""
    severity: str  # 'critical', 'high', 'medium', 'low'
    category: str  # 'crawler_type', 'data_extraction', 'settings'
    issue: str
    baseline_value: str
    current_value: str
    recommendation: str


class CrawlerConsistencyChecker:
    """Check consistency between baseline and validation crawler configurations"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)

    def check_configuration_consistency(self, baseline_file: Path, validation_file: Path) -> List[ConsistencyIssue]:
        """
        Check if baseline and validation crawls used consistent configuration

        Args:
            baseline_file: Path to baseline crawl JSON file
            validation_file: Path to validation crawl JSON file

        Returns:
            List of consistency issues found
        """
        issues = []

        try:
            # Load crawl metadata
            baseline_data = self._load_crawl_metadata(baseline_file)
            validation_data = self._load_crawl_metadata(validation_file)

            # Check crawler type consistency
            issues.extend(self._check_crawler_type(baseline_data, validation_data))

            # Check data extraction consistency
            issues.extend(self._check_data_extraction(baseline_data, validation_data))

            # Check configuration settings
            issues.extend(self._check_crawler_settings(baseline_data, validation_data))

            # Check for truncation indicators
            issues.extend(self._check_truncation_issues(baseline_file, validation_file))

        except Exception as e:
            self.logger.error(f"Error checking crawler consistency: {e}")
            issues.append(ConsistencyIssue(
                severity='critical',
                category='system',
                issue='Failed to check crawler consistency',
                baseline_value='unknown',
                current_value='unknown',
                recommendation=f'Fix error: {e}'
            ))

        return issues

    def _load_crawl_metadata(self, file_path: Path) -> Dict[str, Any]:
        """Load crawl metadata from JSON file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data

    def _check_crawler_type(self, baseline_data: Dict, validation_data: Dict) -> List[ConsistencyIssue]:
        """Check if the same crawler type was used"""
        issues = []

        # Check if both files have crawler information
        baseline_crawler = self._detect_crawler_type(baseline_data)
        validation_crawler = self._detect_crawler_type(validation_data)

        if baseline_crawler != validation_crawler:
            issues.append(ConsistencyIssue(
                severity='critical',
                category='crawler_type',
                issue='Different crawler types used for baseline and validation',
                baseline_value=baseline_crawler,
                current_value=validation_crawler,
                recommendation='Use the same crawler type (custom or screaming-frog) for both baseline and validation crawls'
            ))

        return issues

    def _detect_crawler_type(self, crawl_data: Dict) -> str:
        """Detect which crawler was used based on data structure"""
        if 'seo_elements' in crawl_data:
            return 'screaming-frog'
        elif 'results' in crawl_data and isinstance(crawl_data['results'], list):
            if crawl_data['results'] and 'schema_markup' in crawl_data['results'][0]:
                return 'custom'
        return 'unknown'

    def _check_data_extraction(self, baseline_data: Dict, validation_data: Dict) -> List[ConsistencyIssue]:
        """Check if data extraction methods are consistent"""
        issues = []

        # Sample a few pages and check field completeness
        baseline_sample = self._get_sample_pages(baseline_data, 5)
        validation_sample = self._get_sample_pages(validation_data, 5)

        # Check if similar pages exist in both samples
        common_urls = set(p['url'] for p in baseline_sample) & set(p['url'] for p in validation_sample)

        for url in common_urls:
            baseline_page = next(p for p in baseline_sample if p['url'] == url)
            validation_page = next(p for p in validation_sample if p['url'] == url)

            # Check meta description length consistency
            baseline_meta_len = len(baseline_page.get('meta_description', ''))
            validation_meta_len = len(validation_page.get('meta_description', ''))

            if abs(baseline_meta_len - validation_meta_len) > 50:  # Significant difference
                issues.append(ConsistencyIssue(
                    severity='high',
                    category='data_extraction',
                    issue=f'Meta description length varies significantly between crawls for {url}',
                    baseline_value=f'{baseline_meta_len} characters',
                    current_value=f'{validation_meta_len} characters',
                    recommendation='Check meta description extraction settings for consistency'
                ))

        return issues

    def _get_sample_pages(self, crawl_data: Dict, count: int) -> List[Dict]:
        """Get a sample of pages from crawl data"""
        if 'results' in crawl_data:
            return crawl_data['results'][:count]
        return []

    def _check_crawler_settings(self, baseline_data: Dict, validation_data: Dict) -> List[ConsistencyIssue]:
        """Check if crawler settings appear consistent"""
        issues = []

        # Check total crawl counts for major differences
        baseline_total = baseline_data.get('total_urls', baseline_data.get('successful_crawls', 0))
        validation_total = validation_data.get('total_urls', validation_data.get('successful_crawls', 0))

        if abs(baseline_total - validation_total) / max(baseline_total, validation_total, 1) > 0.2:  # >20% difference
            issues.append(ConsistencyIssue(
                severity='medium',
                category='settings',
                issue='Significant difference in total pages crawled',
                baseline_value=str(baseline_total),
                current_value=str(validation_total),
                recommendation='Check if crawler depth/limit settings are consistent'
            ))

        return issues

    def _check_truncation_issues(self, baseline_file: Path, validation_file: Path) -> List[ConsistencyIssue]:
        """Check for truncation patterns in the data"""
        issues = []

        try:
            baseline_data = self._load_crawl_metadata(baseline_file)
            validation_data = self._load_crawl_metadata(validation_file)

            baseline_pages = self._get_sample_pages(baseline_data, 10)
            validation_pages = self._get_sample_pages(validation_data, 10)

            # Check for consistent truncation patterns
            baseline_truncated = sum(1 for p in baseline_pages
                                   if self._appears_truncated(p.get('meta_description', '')))
            validation_truncated = sum(1 for p in validation_pages
                                     if self._appears_truncated(p.get('meta_description', '')))

            if baseline_truncated > validation_truncated * 2:  # Baseline has significantly more truncation
                issues.append(ConsistencyIssue(
                    severity='high',
                    category='data_extraction',
                    issue='Baseline crawl appears to have truncated meta descriptions',
                    baseline_value=f'{baseline_truncated}/{len(baseline_pages)} truncated',
                    current_value=f'{validation_truncated}/{len(validation_pages)} truncated',
                    recommendation='Re-run baseline crawl with higher meta description length limits'
                ))

        except Exception as e:
            self.logger.warning(f"Could not check truncation issues: {e}")

        return issues

    def _appears_truncated(self, text: str) -> bool:
        """Check if text appears to be truncated"""
        if not text:
            return False

        # Common truncation indicators
        truncation_indicators = [
            text.endswith('...'),
            text.endswith(' and'),
            text.endswith(' or'),
            text.endswith(' the'),
            text.endswith(' a'),
            text.endswith(' an'),
            len(text) in [150, 155, 160]  # Common meta description limits
        ]

        return any(truncation_indicators)

    def generate_consistency_report(self, issues: List[ConsistencyIssue]) -> str:
        """Generate a human-readable consistency report"""
        if not issues:
            return "✅ Crawler configuration appears consistent between baseline and validation crawls."

        report = "⚠️ Crawler Configuration Consistency Issues Found:\n\n"

        by_severity = {}
        for issue in issues:
            if issue.severity not in by_severity:
                by_severity[issue.severity] = []
            by_severity[issue.severity].append(issue)

        severity_order = ['critical', 'high', 'medium', 'low']
        for severity in severity_order:
            if severity in by_severity:
                report += f"🔴 {severity.upper()} Issues:\n"
                for issue in by_severity[severity]:
                    report += f"  • {issue.issue}\n"
                    report += f"    Baseline: {issue.baseline_value}\n"
                    report += f"    Current: {issue.current_value}\n"
                    report += f"    Fix: {issue.recommendation}\n\n"

        return report