#!/usr/bin/env python3
"""
Post-Migration Scanner with Rescan Functionality
Handles post-migration scanning with comparison against pre-migration baseline
Filters out minor formatting issues and focuses on major content changes
"""

import json
import logging
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from urllib.parse import urlparse
import difflib
import re
import unicodedata

@dataclass
class ScanComparison:
    """Results of comparing pre-scan vs post-scan data"""
    resolved_issues: List[Dict[str, Any]]
    remaining_issues: List[Dict[str, Any]]
    new_issues: List[Dict[str, Any]]
    total_pre_issues: int
    total_post_issues: int
    net_change: int
    improvement_percentage: float
    scan_metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class MajorIssueFilter:
    """Filters out minor formatting/spacing issues and focuses on major content changes"""

    # Issues to exclude from comparison (formatting/cosmetic)
    MINOR_ISSUE_TYPES = {
        'whitespace_change',
        'spacing_difference',
        'capitalization_change',
        'line_ending_variation',
        'comment_formatting',
        'indentation_difference',
        'trailing_whitespace',
        'empty_line_difference'
    }

    # Severity levels that qualify as major issues
    MAJOR_SEVERITY_LEVELS = {
        'critical',
        'high',
        'medium'
    }

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)

        # Load custom filters from config if available
        custom_filters = config.get('post_migration', {}).get('major_issue_filter', {})
        if custom_filters.get('minor_issue_types'):
            self.MINOR_ISSUE_TYPES.update(custom_filters['minor_issue_types'])
        if custom_filters.get('major_severity_levels'):
            self.MAJOR_SEVERITY_LEVELS = set(custom_filters['major_severity_levels'])

    def _is_formatting_change(self, baseline_value: str, current_value: str) -> bool:
        """Check if the change is purely formatting/whitespace related"""
        if not baseline_value or not current_value:
            return False

        # Normalize both values for comparison
        baseline_norm = self._normalize_content(baseline_value)
        current_norm = self._normalize_content(current_value)

        # If normalized versions are identical, it's just formatting
        return baseline_norm == current_norm

    def _normalize_content(self, content: str) -> str:
        """Normalize content by removing formatting differences"""
        if not content:
            return ""

        # Convert to string and normalize unicode
        content = str(content)
        content = unicodedata.normalize('NFKC', content)

        # Remove all whitespace variations
        content = re.sub(r'\s+', ' ', content)
        content = content.strip()

        # Normalize case for comparison
        content = content.lower()

        # Remove common formatting artifacts
        content = re.sub(r'[<>"\']', '', content)  # Remove quotes and brackets

        return content

    def is_major_issue(self, issue: Dict[str, Any]) -> bool:
        """Determine if an issue qualifies as a major issue"""

        # Check issue type
        issue_type = issue.get('issue_type', '').lower()
        if issue_type in self.MINOR_ISSUE_TYPES:
            return False

        # Check severity level
        severity = issue.get('severity', '').lower()
        if severity not in self.MAJOR_SEVERITY_LEVELS:
            return False

        # Check if it's just a formatting change
        baseline_value = issue.get('baseline_value', '')
        current_value = issue.get('current_value', '')

        if self._is_formatting_change(baseline_value, current_value):
            return False

        # Check for specific major issue categories
        category = issue.get('category', '').lower()
        major_categories = {
            'seo', 'security', 'performance',
            'functionality', 'broken_links',
            'missing_content', 'structure_change'
        }

        if category in major_categories:
            return True

        # Additional checks for content significance
        if self._is_significant_content_change(baseline_value, current_value):
            return True

        return False

    def _is_significant_content_change(self, baseline: str, current: str, threshold: float = 0.70) -> bool:
        """Check if content change is significant enough to be considered major"""
        if not baseline or not current:
            return True  # Missing content is always significant

        # Calculate content similarity
        similarity = difflib.SequenceMatcher(None, baseline, current).ratio()

        # If similarity is below threshold, it's a significant change
        return similarity < threshold

    def filter_issues(self, issues: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Filter issues into major and minor categories"""
        major_issues = []
        minor_issues = []

        for issue in issues:
            if self.is_major_issue(issue):
                major_issues.append(issue)
            else:
                minor_issues.append(issue)

        self.logger.info(f"Filtered {len(issues)} total issues: {len(major_issues)} major, {len(minor_issues)} minor")
        return major_issues, minor_issues

class PostMigrationScanner:
    """Post-migration scanning with rescan capabilities and major issue filtering"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.major_issue_filter = MajorIssueFilter(config)

        # Initialize data paths
        self.data_dir = Path(config.get('data_directory', 'data'))
        self.reports_dir = Path(config.get('reports_directory', 'reports'))

        # Create directories if they don't exist
        self.data_dir.mkdir(exist_ok=True)
        self.reports_dir.mkdir(exist_ok=True)

    def run_post_migration_scan(self, sites: List[str], crawler_type: str = 'screaming-frog') -> Dict[str, Any]:
        """Run initial post-migration scan and generate comparison report"""

        self.logger.info(f"Starting post-migration scan for {len(sites)} sites")

        # Import crawler classes
        if crawler_type == 'screaming-frog':
            from .screaming_frog import ScreamingFrogCrawler
            crawler = ScreamingFrogCrawler(self.config)
        else:
            from .custom_crawler import CustomCrawler
            crawler = CustomCrawler(self.config)

        # Import validator
        from .validator import SEOValidator
        validator = SEOValidator(self.config)

        scan_results = {}
        comparison_results = {}

        for site in sites:
            self.logger.info(f"Scanning site: {site}")

            try:
                # Run post-migration scan
                post_scan_data = crawler.crawl_site(site, mode='validation')

                # Compare with baseline data
                comparison = validator.compare_site_data(site, post_scan_data)

                # Filter for major issues only
                all_issues = comparison.get('issues', [])
                major_issues, minor_issues = self.major_issue_filter.filter_issues(all_issues)

                # Update comparison with filtered results
                comparison['major_issues'] = major_issues
                comparison['minor_issues'] = minor_issues
                comparison['issues'] = major_issues  # Replace with major issues only

                # Update summary
                summary = comparison.get('summary', {})
                summary['total_major_issues'] = len(major_issues)
                summary['total_minor_issues'] = len(minor_issues)
                summary['total_issues'] = len(major_issues)  # Only count major issues

                scan_results[site] = post_scan_data
                comparison_results[site] = comparison

                self.logger.info(f"Completed scan for {site}: {len(major_issues)} major issues found")

            except Exception as e:
                self.logger.error(f"Failed to scan {site}: {e}")
                comparison_results[site] = {'error': str(e)}

        # Generate comprehensive comparison report
        overall_results = self._generate_comparison_summary(comparison_results)

        # Save results
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        results_file = self.data_dir / f'post_migration_scan_{timestamp}.json'

        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump({
                'scan_results': scan_results,
                'comparison_results': comparison_results,
                'summary': overall_results,
                'timestamp': timestamp,
                'sites': sites,
                'crawler_type': crawler_type
            }, f, indent=2, default=str)

        self.logger.info(f"Post-migration scan completed. Results saved to {results_file}")

        return {
            'results_file': str(results_file),
            'comparison_results': comparison_results,
            'summary': overall_results
        }

    def run_post_migration_rescan(self, previous_scan_file: str, sites: List[str] = None) -> Dict[str, Any]:
        """Run rescan to verify fixes and compare with original pre-migration baseline"""

        self.logger.info("Starting post-migration rescan to verify fixes")

        # Load previous scan results
        with open(previous_scan_file, 'r', encoding='utf-8') as f:
            previous_data = json.load(f)

        previous_comparison = previous_data['comparison_results']

        # Use sites from previous scan if not specified
        if not sites:
            sites = previous_data.get('sites', [])

        # Run new scan
        current_scan_results = self.run_post_migration_scan(sites, previous_data.get('crawler_type', 'screaming-frog'))
        current_comparison = current_scan_results['comparison_results']

        # Compare current rescan with pre-migration baseline AND previous post-migration scan
        rescan_comparison = {}

        for site in sites:
            if site in current_comparison and site in previous_comparison:
                rescan_comparison[site] = self._compare_scan_iterations(
                    site,
                    previous_comparison[site],
                    current_comparison[site]
                )

        # Generate rescan summary
        rescan_summary = self._generate_rescan_summary(rescan_comparison)

        # Save rescan results
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        rescan_file = self.data_dir / f'post_migration_rescan_{timestamp}.json'

        with open(rescan_file, 'w', encoding='utf-8') as f:
            json.dump({
                'rescan_results': current_scan_results,
                'previous_scan_file': previous_scan_file,
                'comparison_with_previous': rescan_comparison,
                'rescan_summary': rescan_summary,
                'timestamp': timestamp,
                'sites': sites
            }, f, indent=2, default=str)

        self.logger.info(f"Post-migration rescan completed. Results saved to {rescan_file}")

        return {
            'results_file': str(rescan_file),
            'rescan_comparison': rescan_comparison,
            'rescan_summary': rescan_summary,
            'current_scan_results': current_scan_results
        }

    def _compare_scan_iterations(self, site: str, previous_scan: Dict[str, Any], current_scan: Dict[str, Any]) -> ScanComparison:
        """Compare two scan iterations to show progress"""

        previous_issues = previous_scan.get('major_issues', [])
        current_issues = current_scan.get('major_issues', [])

        # Find resolved, remaining, and new issues
        resolved_issues = []
        remaining_issues = []
        new_issues = []

        # Convert issues to comparable format (by URL + issue_type)
        def issue_key(issue):
            return f"{issue.get('url', '')}_{issue.get('issue_type', '')}"

        previous_issue_map = {issue_key(issue): issue for issue in previous_issues}
        current_issue_map = {issue_key(issue): issue for issue in current_issues}

        # Find resolved issues (in previous but not in current)
        for key, issue in previous_issue_map.items():
            if key not in current_issue_map:
                resolved_issues.append(issue)
            else:
                remaining_issues.append(current_issue_map[key])

        # Find new issues (in current but not in previous)
        for key, issue in current_issue_map.items():
            if key not in previous_issue_map:
                new_issues.append(issue)

        # Calculate improvements
        total_pre_issues = len(previous_issues)
        total_post_issues = len(current_issues)
        net_change = total_pre_issues - total_post_issues

        if total_pre_issues > 0:
            improvement_percentage = (net_change / total_pre_issues) * 100
        else:
            improvement_percentage = 0.0

        return ScanComparison(
            resolved_issues=resolved_issues,
            remaining_issues=remaining_issues,
            new_issues=new_issues,
            total_pre_issues=total_pre_issues,
            total_post_issues=total_post_issues,
            net_change=net_change,
            improvement_percentage=improvement_percentage,
            scan_metadata={
                'site': site,
                'comparison_timestamp': datetime.now().isoformat()
            }
        )

    def _generate_comparison_summary(self, comparison_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate overall summary of post-migration scan"""

        total_sites = len(comparison_results)
        successful_scans = len([r for r in comparison_results.values() if 'error' not in r])
        failed_scans = total_sites - successful_scans

        total_major_issues = 0
        total_minor_issues = 0
        sites_with_major_issues = 0

        for site, result in comparison_results.items():
            if 'error' not in result:
                major_issues = len(result.get('major_issues', []))
                minor_issues = len(result.get('minor_issues', []))

                total_major_issues += major_issues
                total_minor_issues += minor_issues

                if major_issues > 0:
                    sites_with_major_issues += 1

        return {
            'total_sites': total_sites,
            'successful_scans': successful_scans,
            'failed_scans': failed_scans,
            'total_major_issues': total_major_issues,
            'total_minor_issues': total_minor_issues,
            'sites_with_major_issues': sites_with_major_issues,
            'sites_with_no_major_issues': successful_scans - sites_with_major_issues,
            'major_issue_rate': (sites_with_major_issues / successful_scans * 100) if successful_scans > 0 else 0
        }

    def _generate_rescan_summary(self, rescan_comparison: Dict[str, Any]) -> Dict[str, Any]:
        """Generate summary of rescan showing improvement progress"""

        total_sites = len(rescan_comparison)
        total_resolved = sum(len(comp.resolved_issues) for comp in rescan_comparison.values() if isinstance(comp, ScanComparison))
        total_remaining = sum(len(comp.remaining_issues) for comp in rescan_comparison.values() if isinstance(comp, ScanComparison))
        total_new = sum(len(comp.new_issues) for comp in rescan_comparison.values() if isinstance(comp, ScanComparison))

        # Calculate overall improvement
        total_net_change = sum(comp.net_change for comp in rescan_comparison.values() if isinstance(comp, ScanComparison))

        sites_improved = len([comp for comp in rescan_comparison.values() if isinstance(comp, ScanComparison) and comp.net_change > 0])
        sites_worsened = len([comp for comp in rescan_comparison.values() if isinstance(comp, ScanComparison) and comp.net_change < 0])
        sites_unchanged = total_sites - sites_improved - sites_worsened

        return {
            'total_sites': total_sites,
            'total_resolved_issues': total_resolved,
            'total_remaining_issues': total_remaining,
            'total_new_issues': total_new,
            'net_change': total_net_change,
            'sites_improved': sites_improved,
            'sites_worsened': sites_worsened,
            'sites_unchanged': sites_unchanged,
            'overall_improvement': total_net_change > 0
        }

    def print_scan_results(self, scan_results: Dict[str, Any], show_minor_issues: bool = True):
        """Print formatted scan results to console"""

        summary = scan_results.get('summary', {})
        comparison_results = scan_results.get('comparison_results', {})

        print("\n" + "="*60)
        print("📊 POST-MIGRATION SCAN RESULTS")
        print("="*60)

        print(f"📈 Sites Scanned: {summary.get('successful_scans', 0)}/{summary.get('total_sites', 0)}")

        major_issues = summary.get('total_major_issues', 0)
        minor_issues = summary.get('total_minor_issues', 0)

        if major_issues == 0:
            print("✅ NO MAJOR ISSUES FOUND - Migration appears successful!")
        else:
            print(f"⚠️  {major_issues} MAJOR ISSUES found across {summary.get('sites_with_major_issues', 0)} sites")

        if show_minor_issues and minor_issues > 0:
            print(f"📝 {minor_issues} minor formatting/wording issues (tracked separately)")

        print(f"\n🎯 Major Issue Rate: {summary.get('major_issue_rate', 0):.1f}%")

        # Show per-site breakdown
        print(f"\n📋 Site-by-Site Results:")
        for site, result in comparison_results.items():
            if 'error' in result:
                print(f"   ❌ {site}: Scan failed - {result['error'][:50]}...")
            else:
                major_count = len(result.get('major_issues', []))
                minor_count = len(result.get('minor_issues', []))
                if major_count == 0:
                    if minor_count > 0:
                        print(f"   ✅ {site}: No major issues ({minor_count} minor)")
                    else:
                        print(f"   ✅ {site}: No issues found")
                else:
                    if minor_count > 0:
                        print(f"   ⚠️  {site}: {major_count} major issues ({minor_count} minor)")
                    else:
                        print(f"   ⚠️  {site}: {major_count} major issues")

        print("="*60)

    def print_rescan_results(self, rescan_results: Dict[str, Any]):
        """Print formatted rescan comparison results"""

        summary = rescan_results.get('rescan_summary', {})

        print("\n" + "="*60)
        print("🔄 POST-MIGRATION RESCAN RESULTS")
        print("="*60)

        print("📊 Comparison with Previous Scan:")
        print(f"   ✅ Issues Resolved: {summary.get('total_resolved_issues', 0)}")
        print(f"   ⚠️  Issues Remaining: {summary.get('total_remaining_issues', 0)}")
        print(f"   ❌ New Issues: {summary.get('total_new_issues', 0)}")
        print(f"   📈 Net Change: {summary.get('net_change', 0):+d} issues")

        if summary.get('overall_improvement', False):
            print("✅ OVERALL IMPROVEMENT DETECTED")
        else:
            print("⚠️  No overall improvement detected")

        print(f"\n🏆 Site Progress:")
        print(f"   📈 Sites Improved: {summary.get('sites_improved', 0)}")
        print(f"   📉 Sites Worsened: {summary.get('sites_worsened', 0)}")
        print(f"   ➡️  Sites Unchanged: {summary.get('sites_unchanged', 0)}")

        print("="*60)