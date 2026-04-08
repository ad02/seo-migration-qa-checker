#!/usr/bin/env python3
"""
SEO Migration QA Checker
Production-ready tool for validating SEO migrations from RankMath to SEOPress

Author: SEO QA Team
Version: 1.0.0
License: MIT
"""

import os
import sys
import argparse
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import yaml

# Add src directory to Python path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from src.config_manager import ConfigManager
from src.custom_crawler import CustomCrawler
from src.screaming_frog import ScreamingFrogCrawler
from src.validator import SEOValidator
from src.report_generator import ReportGenerator
from src.progress_indicator import LoadingContext, BatchProgressTracker, Colors as ProgressColors
from src.post_migration_scanner import PostMigrationScanner

class Colors:
    """ANSI color codes for terminal output"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

class SEOQAChecker:
    """SEO Migration QA Checker - Production Ready"""

    def __init__(self):
        self.config_manager = None
        self.config = None
        self.logger = None
        self.setup_logging()

    def setup_logging(self):
        """Setup logging configuration"""
        log_dir = Path('logs')
        log_dir.mkdir(exist_ok=True)

        log_file = log_dir / f"seo_migration_checker_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)

    def print_banner(self):
        """Print application banner"""
        banner = f"""
{Colors.HEADER}{Colors.BOLD}
================================================================
            RankMath to SEOPress Migration Tool
                   SEO Change Detector
================================================================
{Colors.ENDC}
{Colors.OKCYAN}Welcome to the SEO Migration QA Checker!{Colors.ENDC}
{Colors.OKBLUE}This tool helps you validate your migration and detect any changes.{Colors.ENDC}
"""
        print(banner)

    def print_menu(self, title: str, options: List[str], colors: str = Colors.OKBLUE) -> int:
        """Print menu and get user selection"""
        print(f"\n{colors}{Colors.BOLD}{title}{Colors.ENDC}")
        print("=" * len(title))

        for i, option in enumerate(options, 1):
            print(f"{Colors.OKCYAN}{i}.{Colors.ENDC} {option}")

        while True:
            try:
                choice = input(f"\n{Colors.BOLD}Enter your choice (1-{len(options)}): {Colors.ENDC}")
                choice_num = int(choice)
                if 1 <= choice_num <= len(options):
                    return choice_num - 1
                else:
                    print(f"{Colors.WARNING}Please enter a number between 1 and {len(options)}{Colors.ENDC}")
            except ValueError:
                print(f"{Colors.WARNING}Please enter a valid number{Colors.ENDC}")
            except KeyboardInterrupt:
                print(f"\n{Colors.WARNING}Operation cancelled by user{Colors.ENDC}")
                sys.exit(0)

    def get_user_input(self, prompt: str, default: str = None, required: bool = True) -> str:
        """Get user input with validation"""
        full_prompt = f"{Colors.BOLD}{prompt}{Colors.ENDC}"
        if default:
            full_prompt += f" [{default}]"
        full_prompt += ": "

        while True:
            try:
                value = input(full_prompt).strip()
                if not value and default:
                    return default
                elif not value and required:
                    print(f"{Colors.WARNING}This field is required{Colors.ENDC}")
                    continue
                return value
            except KeyboardInterrupt:
                print(f"\n{Colors.WARNING}Operation cancelled by user{Colors.ENDC}")
                sys.exit(0)

    def confirm_action(self, message: str) -> bool:
        """Get user confirmation"""
        while True:
            try:
                response = input(f"{Colors.BOLD}{message} (y/n): {Colors.ENDC}").strip().lower()
                if response in ['y', 'yes']:
                    return True
                elif response in ['n', 'no']:
                    return False
                else:
                    print(f"{Colors.WARNING}Please enter 'y' or 'n'{Colors.ENDC}")
            except KeyboardInterrupt:
                print(f"\n{Colors.WARNING}Operation cancelled by user{Colors.ENDC}")
                sys.exit(0)

    def load_configuration(self):
        """Load and validate configuration"""
        print(f"\n{Colors.OKBLUE}Loading configuration...{Colors.ENDC}")

        config_file = "config/config.yaml"
        if not Path(config_file).exists():
            print(f"{Colors.FAIL}Configuration file '{config_file}' not found!{Colors.ENDC}")
            print(f"{Colors.OKBLUE}Creating default configuration...{Colors.ENDC}")
            self.create_default_config()

        try:
            self.config_manager = ConfigManager(config_file)
            self.config = self.config_manager.load_config()
            print(f"{Colors.OKGREEN}[OK] Configuration loaded successfully{Colors.ENDC}")
            print(f"{Colors.OKGREEN}[OK] {len(self.config.get('sites', []))} sites configured{Colors.ENDC}")
        except Exception as e:
            print(f"{Colors.FAIL}Failed to load configuration: {e}{Colors.ENDC}")
            sys.exit(1)

    def create_default_config(self):
        """Create a default configuration file"""
        config_dir = Path("config")
        config_dir.mkdir(exist_ok=True)

        default_config = {
            'sites': [],
            'data_directory': 'data',
            'reports_directory': 'data/reports',
            'crawl_delay': 1,
            'max_pages': 1000,
            'timeout': 30,
            'user_agent': 'SEO-Migration-QA-Checker/1.0',
            'report_formats': ['html', 'csv'],
            'validation_rules': {
                'title_tags': True,
                'meta_descriptions': True,
                'h1_tags': True,
                'canonical_urls': True,
                'redirects': True,
                'broken_links': True,
                'images_alt_text': True,
                'structured_data': True
            }
        }

        config_file = config_dir / "config.yaml"
        with open(config_file, 'w', encoding='utf-8') as f:
            yaml.dump(default_config, f, default_flow_style=False, indent=2)

        print(f"{Colors.OKGREEN}[OK] Default configuration created at {config_file}{Colors.ENDC}")

    def select_workflow(self) -> str:
        """Select main workflow"""
        workflows = [
            "🚀 Full Migration Workflow - Complete baseline, validation & change detection",
            "🔄 Post-Migration Scanner - Scan after migration and verify fixes",
            "⚙️  Advanced Options - Custom configuration and tools"
        ]

        choice = self.print_menu("What would you like to do?", workflows, Colors.HEADER)

        workflow_map = {
            0: "full_migration",
            1: "post_migration",
            2: "advanced"
        }

        return workflow_map[choice]

    def select_sites(self) -> List[str]:
        """Select sites to process"""
        configured_sites = self.config.get('sites', [])

        if not configured_sites:
            print(f"{Colors.WARNING}No sites configured in config.yaml{Colors.ENDC}")
            site_url = self.get_user_input("Enter site URL")
            return [site_url]

        print(f"\n{Colors.OKBLUE}Available sites from configuration:{Colors.ENDC}")
        for i, site in enumerate(configured_sites, 1):
            print(f"{Colors.OKCYAN}{i}.{Colors.ENDC} {site}")

        options = [
            "Process all configured sites",
            "Select specific sites",
            "Enter custom site URL"
        ]

        choice = self.print_menu("Site Selection", options)

        if choice == 0:  # All sites
            return configured_sites
        elif choice == 1:  # Select specific
            selected = []
            for site in configured_sites:
                if self.confirm_action(f"Include {site}?"):
                    selected.append(site)
            return selected if selected else [configured_sites[0]]
        else:  # Custom URL
            site_url = self.get_user_input("Enter site URL")
            return [site_url]

    def select_crawler(self) -> str:
        """Select crawler type"""
        crawlers = [
            "Enhanced Python Crawler (Recommended - No dependencies, chain redirects, online ready)",
            "Screaming Frog (Requires license and installation)"
        ]

        choice = self.print_menu("Select Crawler", crawlers)
        return "custom" if choice == 0 else "screaming-frog"

    def select_output_format(self) -> str:
        """Select output format"""
        formats = [
            "Both HTML and CSV (Recommended)",
            "HTML only",
            "CSV only"
        ]

        choice = self.print_menu("Select Output Format", formats)
        format_map = {0: "both", 1: "html", 2: "csv"}
        return format_map[choice]

    def run_full_migration_workflow(self):
        """Run the complete migration workflow"""
        print(f"\n{Colors.HEADER}{Colors.BOLD}🚀 FULL MIGRATION WORKFLOW{Colors.ENDC}")
        print("This will guide you through the complete SEO migration validation process.")

        if not self.confirm_action("Continue with Full Migration Workflow?"):
            return

        sites = self.select_sites()
        crawler_type = self.select_crawler()
        output_format = self.select_output_format()

        print(f"\n{Colors.OKBLUE}Workflow Summary:{Colors.ENDC}")
        print(f"• Sites: {len(sites)} site(s)")
        print(f"• Crawler: {'Enhanced Python Crawler' if crawler_type == 'custom' else 'Screaming Frog'}")
        print(f"• Output: {output_format}")

        if not self.confirm_action("Start the workflow?"):
            return

        # Step 1: Baseline
        print(f"\n{Colors.HEADER}Step 1: Capturing Baseline Data{Colors.ENDC}")
        self.run_mode("baseline", sites, crawler_type, output_format)

        # Step 2: Ask for validation
        print(f"\n{Colors.OKBLUE}Baseline capture completed!{Colors.ENDC}")
        if self.confirm_action("Ready to run validation? (Make sure migration is complete)"):
            print(f"\n{Colors.HEADER}Step 2: Running Validation{Colors.ENDC}")
            self.run_mode("validate", sites, crawler_type, output_format)

            # Step 3: Generate reports
            print(f"\n{Colors.HEADER}Step 3: Generating Reports{Colors.ENDC}")
            self.run_mode("compare", sites, crawler_type, output_format)

            # Automatically run post-migration scan and comparison after Step 3
            print(f"\n{Colors.OKGREEN}Step 3 completed! Now running post-migration scan and comparison...{Colors.ENDC}")
            self.run_post_migration_scan_and_compare(sites, crawler_type, output_format)

        print(f"\n{Colors.OKGREEN}{Colors.BOLD}🎉 Full Migration Workflow completed!{Colors.ENDC}")

    def run_mode(self, mode: str, sites: List[str], crawler_type: str, output_format: str):
        """Run a specific mode with enhanced progress tracking"""
        try:
            # Initialize components with loading indicator
            with LoadingContext(f"[INIT] Initializing {mode} mode") as loading:
                if crawler_type == "custom":
                    crawler = CustomCrawler(self.config)
                    crawler_name = "Enhanced Python Crawler"
                else:
                    crawler = ScreamingFrogCrawler(self.config)
                    crawler_name = "Screaming Frog"

                validator = SEOValidator(self.config)
                report_generator = ReportGenerator(self.config)
                loading.set_final_message(f"Initialized {crawler_name} for {mode} mode")

            # Initialize batch tracker
            operation_name = {
                "baseline": "Capturing baseline",
                "validate": "Validating",
                "compare": "Comparing"
            }.get(mode, f"Processing {mode}")

            tracker = BatchProgressTracker(len(sites), operation_name)
            results = {}

            for i, site in enumerate(sites, 1):
                site_display = site if len(site) <= 50 else site[:47] + "..."

                with tracker.start_item(f"{site_display} ({i}/{len(sites)})") as loading:
                    try:
                        if mode == "baseline":
                            loading.update("[CRAWL] Scanning website for baseline data")
                            result = crawler.crawl_site(site, mode='baseline')
                            results[site] = result
                            loading.set_final_message(f"Baseline captured for {site_display}")

                        elif mode == "validate":
                            loading.update("[CRAWL] Scanning current website state")
                            current_data = crawler.crawl_site(site, mode='validation')
                            loading.update("[COMPARE] Comparing with baseline data")
                            comparison = validator.compare_site_data(site, current_data)
                            results[site] = comparison

                            issues_count = comparison.get('summary', {}).get('total_issues', 0)
                            if issues_count > 0:
                                loading.set_final_message(f"Validation completed: {issues_count} issues found")
                            else:
                                loading.set_final_message(f"Validation completed: No issues found")

                        elif mode == "compare":
                            loading.update("[COMPARE] Comparing baseline vs current data")
                            comparison = validator.compare_site_data(site)
                            if 'error' not in comparison:
                                loading.update("[REPORT] Generating reports")
                                # Use config defaults unless specific format requested
                                if output_format == 'html':
                                    report_generator.generate_reports(comparison, ['html'])
                                elif output_format == 'json':
                                    report_generator.generate_reports(comparison, ['json'])
                                else:  # 'both' or default - use config defaults
                                    report_generator.generate_reports(comparison)
                            results[site] = comparison
                            loading.set_final_message(f"Reports generated for {site_display}")

                        tracker.complete_item(True)

                    except Exception as e:
                        loading.set_final_message(f"Failed: {str(e)[:50]}...", success=False)
                        results[site] = {'error': str(e)}
                        tracker.complete_item(False)

            # Display enhanced summary
            print(f"\n{Colors.HEADER}{Colors.BOLD}{mode.upper()} MODE SUMMARY{Colors.ENDC}")
            print("=" * 50)
            print(f"{Colors.OKGREEN}{tracker.get_summary()}{Colors.ENDC}")

            # Show detailed results for validation/compare modes
            if mode in ['validate', 'compare']:
                total_issues = sum(
                    r.get('summary', {}).get('total_issues', 0)
                    for r in results.values()
                    if 'error' not in r
                )

                if total_issues > 0:
                    print(f"{Colors.WARNING}[WARN] Total issues found: {total_issues}{Colors.ENDC}")
                else:
                    print(f"{Colors.OKGREEN}[SUCCESS] No issues found - Migration appears successful!{Colors.ENDC}")

        except Exception as e:
            print(f"{Colors.FAIL}[ERROR] Error running {mode}: {e}{Colors.ENDC}")

    def run_post_migration_scan_and_compare(self, sites: List[str], crawler_type: str, output_format: str):
        """Run fresh post-migration scan and compare with baseline data"""
        print(f"\n{Colors.HEADER}{Colors.BOLD}POST-MIGRATION SCAN & COMPARISON{Colors.ENDC}")
        print("This will perform a fresh scan of your website after migration and compare with baseline.")

        try:
            # Initialize components with loading indicator
            with LoadingContext(f"[INIT] Initializing post-migration scanner") as loading:
                if crawler_type == "custom":
                    crawler = CustomCrawler(self.config)
                    crawler_name = "Enhanced Python Crawler"
                else:
                    crawler = ScreamingFrogCrawler(self.config)
                    crawler_name = "Screaming Frog"

                validator = SEOValidator(self.config)
                report_generator = ReportGenerator(self.config)
                loading.set_final_message(f"Initialized {crawler_name} for post-migration analysis")

            # Initialize batch tracker for post-migration scanning
            tracker = BatchProgressTracker(len(sites), "Post-migration scanning")
            total_changes_found = 0
            sites_with_changes = 0

            for i, site in enumerate(sites, 1):
                site_display = site if len(site) <= 50 else site[:47] + "..."

                with tracker.start_item(f"{site_display} ({i}/{len(sites)})") as loading:
                    try:
                        # Step 1: Perform fresh post-migration scan
                        loading.update("[SCAN] Performing fresh scan of post-migration website")
                        crawl_result = crawler.crawl_site(site, mode='validation')

                        if 'error' in crawl_result:
                            loading.set_final_message(f"Scan failed: {crawl_result.get('error', 'Unknown error')[:50]}...", success=False)
                            tracker.complete_item(False)
                            continue

                        # Step 2: Compare with baseline data
                        loading.update("[COMPARE] Comparing with pre-migration baseline")
                        comparison_result = validator.compare_site_data(site, crawl_result)

                        if 'error' not in comparison_result:
                            # Count issues/changes found
                            total_issues = comparison_result.get('summary', {}).get('total_issues', 0)

                            if total_issues > 0:
                                total_changes_found += total_issues
                                sites_with_changes += 1

                                # Generate detailed reports
                                loading.update("[REPORT] Generating change analysis reports")
                                if output_format == 'html':
                                    report_generator.generate_reports(comparison_result, ['html'])
                                elif output_format == 'json':
                                    report_generator.generate_reports(comparison_result, ['json'])
                                else:  # 'both' or default - use config defaults
                                    report_generator.generate_reports(comparison_result)

                                loading.set_final_message(f"Found {total_issues} changes from baseline")
                            else:
                                loading.set_final_message(f"No changes detected - Migration successful!")

                        else:
                            loading.set_final_message(f"Comparison failed: {comparison_result.get('error', 'Unknown error')[:50]}...", success=False)
                            tracker.complete_item(False)
                            continue

                        tracker.complete_item(True)

                    except Exception as e:
                        loading.set_final_message(f"Failed: {str(e)[:50]}...", success=False)
                        tracker.complete_item(False)
                        self.logger.error(f"Failed post-migration scan for {site}: {e}")

            # Display comprehensive summary
            print(f"\n{Colors.HEADER}{Colors.BOLD}POST-MIGRATION ANALYSIS SUMMARY{Colors.ENDC}")
            print("=" * 60)
            print(f"{Colors.OKGREEN}{tracker.get_summary()}{Colors.ENDC}")

            if total_changes_found == 0:
                print(f"{Colors.OKGREEN}{Colors.BOLD}[SUCCESS] MIGRATION SUCCESSFUL! NO CHANGES DETECTED{Colors.ENDC}")
                print(f"{Colors.OKGREEN}All {len(sites)} site(s) show no differences between pre and post-migration scans.{Colors.ENDC}")
                print(f"{Colors.OKGREEN}Your SEOPress migration has been completed successfully with no SEO impact!{Colors.ENDC}")
            else:
                print(f"{Colors.WARNING}{Colors.BOLD}[CHANGES] MIGRATION CHANGES DETECTED - REVIEW REQUIRED{Colors.ENDC}")
                print(f"{Colors.WARNING}Found {total_changes_found} total changes between pre and post-migration scans across {sites_with_changes} site(s).{Colors.ENDC}")
                print(f"{Colors.OKBLUE}[REPORTS] Detailed comparison reports have been generated showing all changes.{Colors.ENDC}")
                print(f"{Colors.OKBLUE}[LOCATION] Report location: data/reports/ directory{Colors.ENDC}")
                print(f"{Colors.OKBLUE}[ACTION] Please review these reports to understand what changed during migration.{Colors.ENDC}")

                # Additional helpful information
                print(f"\n{Colors.OKBLUE}Next Steps:{Colors.ENDC}")
                print(f"  • Review detailed reports in data/reports/ directory")
                print(f"  • Check critical and high-priority changes first")
                print(f"  • Verify that changes are expected migration effects")
                print(f"  • Update any broken links or references as needed")

            print("=" * 60)

        except Exception as e:
            print(f"{Colors.FAIL}[ERROR] Post-migration scan failed: {e}{Colors.ENDC}")
            self.logger.error(f"Post-migration scan and comparison failed: {e}")

    def run_post_migration_workflow(self):
        """Run post-migration scanning workflow with rescan options"""
        print(f"\n{Colors.HEADER}{Colors.BOLD}🔄 Post-Migration Scanner Workflow{Colors.ENDC}")
        print("This tool helps you scan after migration and verify your fixes.")
        print()

        post_scanner = PostMigrationScanner(self.config)

        # Select sites to scan
        sites = self.select_sites()
        crawler_type = self.select_crawler()

        print(f"\n{Colors.OKBLUE}Post-Migration Scan Configuration:{Colors.ENDC}")
        print(f"• Sites: {len(sites)} site(s)")
        print(f"• Crawler: {'Enhanced Python Crawler' if crawler_type == 'custom' else 'Screaming Frog'}")
        print(f"• Filter: Major issues only (excludes formatting/spacing)")

        # Run initial post-migration scan
        print(f"\n{Colors.HEADER}{Colors.BOLD}Running Post-Migration Scan{Colors.ENDC}")
        print("Comparing current state with pre-migration baseline...")

        with LoadingContext(f"Scanning {len(sites)} sites"):
            scan_results = post_scanner.run_post_migration_scan(sites, crawler_type)

        # Display results
        post_scanner.print_scan_results(scan_results)

        # Post-scan options menu - Check if any major issues were found
        major_issues_found = any(
            len(result.get('major_issues', [])) > 0
            for result in scan_results.get('comparison_results', {}).values()
            if 'error' not in result
        )

        while True:
            print(f"\n{Colors.HEADER}{Colors.BOLD}Post-Migration Scan Complete{Colors.ENDC}")

            if major_issues_found:
                print(f"{Colors.WARNING}Issues were found in your post-migration scan.{Colors.ENDC}")
                print(f"{Colors.OKBLUE}After fixing the identified issues, you can rerun the scan to verify your fixes.{Colors.ENDC}")
            else:
                print(f"{Colors.OKGREEN}Great! No major issues found in your migration.{Colors.ENDC}")

            options = [
                "🔄 Run post scan again (after fixing issues)" if major_issues_found else "🔄 Run post scan again",
                "📊 View detailed scan results",
                "📝 View minor issues (formatting/wording)",
                "📁 Show reports location",
                "🏁 End scanning session"
            ]

            choice = self.print_menu("What would you like to do next?", options, Colors.OKBLUE)

            if choice == 0:  # Rerun scan
                if major_issues_found:
                    if self.confirm_action("Have you fixed the issues identified in the previous scan?"):
                        print(f"\n{Colors.OKBLUE}Running post-migration scan again to verify your fixes...{Colors.ENDC}")
                        print("This will scan your site again and compare with both:")
                        print("• The original pre-migration baseline")
                        print("• Your previous post-migration scan results")
                    else:
                        print(f"\n{Colors.WARNING}Please fix the identified issues first, then rerun the scan.{Colors.ENDC}")
                        continue
                else:
                    print(f"\n{Colors.OKBLUE}Running post-migration scan again...{Colors.ENDC}")
                    print("This will perform a fresh scan and comparison.")

                with LoadingContext("Running rescan"):
                    rescan_results = post_scanner.run_post_migration_rescan(
                        scan_results['results_file'],
                        sites
                    )

                # Display rescan results
                post_scanner.print_rescan_results(rescan_results)

                # Update scan_results to the latest for potential future rescans
                scan_results = rescan_results['current_scan_results']

                # Update major_issues_found status for next iteration
                major_issues_found = any(
                    len(result.get('major_issues', [])) > 0
                    for result in scan_results.get('comparison_results', {}).values()
                    if 'error' not in result
                )

            elif choice == 1:  # View detailed results
                self.show_detailed_scan_results(scan_results)

            elif choice == 2:  # View minor issues
                self.show_minor_issues(scan_results)

            elif choice == 3:  # Show reports location
                results_file = scan_results.get('results_file', '')
                if results_file:
                    reports_dir = Path(results_file).parent
                    print(f"\n{Colors.OKBLUE}Reports Location:{Colors.ENDC}")
                    print(f"📁 {reports_dir.absolute()}")

            elif choice == 4:  # End
                if major_issues_found:
                    if self.confirm_action("You still have unresolved issues. Are you sure you want to end the scanning session?"):
                        break
                    else:
                        continue
                else:
                    print(f"\n{Colors.OKGREEN}Excellent! No major issues found in your migration.{Colors.ENDC}")
                    break

        if major_issues_found:
            print(f"\n{Colors.WARNING}Session ended with unresolved issues.{Colors.ENDC}")
            print(f"{Colors.OKBLUE}You can run this tool again later to verify fixes.{Colors.ENDC}")
        else:
            print(f"\n{Colors.OKGREEN}🎉 Post-migration scanning completed successfully!{Colors.ENDC}")
            print(f"{Colors.OKGREEN}Your migration validation is complete with no major issues.{Colors.ENDC}")

    def show_detailed_scan_results(self, scan_results: Dict[str, Any]):
        """Show detailed breakdown of scan results"""
        print(f"\n{Colors.HEADER}{Colors.BOLD}📊 Detailed Scan Results{Colors.ENDC}")
        print("="*60)

        comparison_results = scan_results.get('comparison_results', {})

        for site, result in comparison_results.items():
            print(f"\n{Colors.OKBLUE}{Colors.BOLD}Site: {site}{Colors.ENDC}")

            if 'error' in result:
                print(f"   ❌ Scan Error: {result['error']}")
                continue

            major_issues = result.get('major_issues', [])
            minor_issues = result.get('minor_issues', [])

            print(f"   🎯 Major Issues: {len(major_issues)}")
            print(f"   📝 Minor Issues (filtered): {len(minor_issues)}")

            if major_issues:
                print(f"\n   {Colors.WARNING}Major Issues Found:{Colors.ENDC}")
                for i, issue in enumerate(major_issues[:5], 1):  # Show first 5
                    severity = issue.get('severity', 'unknown')
                    issue_type = issue.get('issue_type', 'unknown')
                    url = issue.get('url', 'unknown')

                    severity_color = Colors.FAIL if severity == 'critical' else Colors.WARNING
                    print(f"   {i}. {severity_color}[{severity.upper()}]{Colors.ENDC} {issue_type}")
                    print(f"      URL: {url[:80]}{'...' if len(url) > 80 else ''}")

                if len(major_issues) > 5:
                    print(f"   ... and {len(major_issues) - 5} more issues")
            else:
                print(f"   ✅ No major issues found")

        print("="*60)

    def show_minor_issues(self, scan_results: Dict[str, Any]):
        """Show detailed breakdown of minor issues (formatting/wording changes)"""
        print(f"\n{Colors.HEADER}{Colors.BOLD}📝 Minor Issues (Formatting/Wording Changes){Colors.ENDC}")
        print("="*60)
        print(f"{Colors.OKCYAN}These are cosmetic changes that don't affect SEO functionality:{Colors.ENDC}")

        comparison_results = scan_results.get('comparison_results', {})
        total_minor_issues = 0

        for site, result in comparison_results.items():
            if 'error' in result:
                continue

            minor_issues = result.get('minor_issues', [])
            if not minor_issues:
                continue

            total_minor_issues += len(minor_issues)
            print(f"\n{Colors.OKBLUE}{Colors.BOLD}Site: {site}{Colors.ENDC}")
            print(f"   📝 Minor Issues Found: {len(minor_issues)}")

            # Group minor issues by type
            issue_types = {}
            for issue in minor_issues:
                issue_type = issue.get('issue_type', 'unknown')
                if issue_type not in issue_types:
                    issue_types[issue_type] = []
                issue_types[issue_type].append(issue)

            # Show breakdown by type
            for issue_type, issues in issue_types.items():
                print(f"\n   {Colors.WARNING}• {issue_type.replace('_', ' ').title()}:{Colors.ENDC} {len(issues)} issues")

                # Show first few examples
                for i, issue in enumerate(issues[:3], 1):
                    url = issue.get('url', 'unknown')
                    baseline_value = str(issue.get('baseline_value', ''))[:50]
                    current_value = str(issue.get('current_value', ''))[:50]

                    print(f"     {i}. URL: {url[:60]}{'...' if len(url) > 60 else ''}")
                    if baseline_value and current_value:
                        print(f"        Before: \"{baseline_value}{'...' if len(str(issue.get('baseline_value', ''))) > 50 else ''}\"")
                        print(f"        After:  \"{current_value}{'...' if len(str(issue.get('current_value', ''))) > 50 else ''}\"")

                if len(issues) > 3:
                    print(f"     ... and {len(issues) - 3} more similar issues")

        if total_minor_issues == 0:
            print(f"\n{Colors.OKGREEN}✅ No minor formatting/wording issues found!{Colors.ENDC}")
        else:
            print(f"\n{Colors.OKCYAN}📊 Total Minor Issues: {total_minor_issues}{Colors.ENDC}")
            print(f"{Colors.OKCYAN}💡 These changes are typically safe and don't require fixes.{Colors.ENDC}")

        print("="*60)

    def run(self):
        """Main application loop"""
        try:
            self.print_banner()
            self.load_configuration()

            # Select workflow
            workflow = self.select_workflow()

            if workflow == "full_migration":
                self.run_full_migration_workflow()
            elif workflow == "post_migration":
                self.run_post_migration_workflow()
            elif workflow == "advanced":
                print(f"{Colors.WARNING}Advanced options not implemented in production version{Colors.ENDC}")

            print(f"\n{Colors.OKGREEN}{Colors.BOLD}Thank you for using SEO Migration QA Checker! 🎉{Colors.ENDC}")

        except KeyboardInterrupt:
            print(f"\n{Colors.WARNING}Operation cancelled by user{Colors.ENDC}")
        except Exception as e:
            print(f"\n{Colors.FAIL}Unexpected error: {e}{Colors.ENDC}")
            self.logger.error(f"Unexpected error: {e}")

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="SEO Migration QA Checker - Validate RankMath to SEOPress migrations",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python seo_qa_checker.py                    # Interactive mode
  python seo_qa_checker.py --help             # Show this help
        """
    )

    parser.add_argument(
        '--version',
        action='version',
        version='SEO Migration QA Checker v1.0.0'
    )

    args = parser.parse_args()

    checker = SEOQAChecker()
    checker.run()

if __name__ == "__main__":
    main()