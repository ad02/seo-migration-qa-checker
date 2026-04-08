"""
Migration Summary Generator
Provides comprehensive summaries of migration issues found during pre/post migration analysis
"""

import logging
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass
from enum import Enum

class IssueSeverity(Enum):
    CRITICAL = "🔴 CRITICAL"
    HIGH = "🟠 HIGH"
    MEDIUM = "🟡 MEDIUM"
    LOW = "🟢 LOW"
    INFO = "ℹ️  INFO"

@dataclass
class IssueCategory:
    name: str
    count: int
    severity: IssueSeverity
    description: str
    examples: List[str]

class MigrationSummaryGenerator:
    """Generates comprehensive summaries of migration analysis results"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Define issue severity mapping
        self.severity_mapping = {
            'meta_titles': IssueSeverity.HIGH,
            'meta_descriptions': IssueSeverity.MEDIUM,
            'url_structure': IssueSeverity.CRITICAL,
            'alt_text': IssueSeverity.LOW,
            'redirect_chains': IssueSeverity.CRITICAL,
            'response_codes': IssueSeverity.CRITICAL,
            'sitemaps': IssueSeverity.MEDIUM,
            'scan_coverage': IssueSeverity.INFO
        }
        
        # Define user-friendly descriptions
        self.category_descriptions = {
            'meta_titles': "Page titles that changed between scans",
            'meta_descriptions': "Meta descriptions that were modified",
            'url_structure': "URL structure changes that may break links",
            'alt_text': "Image alt text modifications",
            'redirect_chains': "Redirect configuration changes",
            'response_codes': "HTTP status code changes",
            'sitemaps': "Sitemap structure modifications",
            'scan_coverage': "Differences in pages crawled"
        }
    
    def generate_summary(self, changes: Dict[str, List[Dict]], mode: str = "detect-changes") -> Dict[str, Any]:
        """Generate a comprehensive summary of migration issues"""
        
        # Calculate totals and categorize issues
        total_issues = 0
        categories = []
        critical_issues = 0
        high_issues = 0
        
        for category_name, category_changes in changes.items():
            if not category_changes:
                continue
                
            # Filter out unchanged items for actual issue count
            actual_changes = [change for change in category_changes 
                            if not change.get('change_type', '').endswith('_unchanged')]
            
            if not actual_changes:
                continue
                
            count = len(actual_changes)
            total_issues += count
            
            severity = self.severity_mapping.get(category_name, IssueSeverity.MEDIUM)
            description = self.category_descriptions.get(category_name, f"{category_name.replace('_', ' ').title()} changes")
            
            # Count severity levels
            if severity == IssueSeverity.CRITICAL:
                critical_issues += count
            elif severity == IssueSeverity.HIGH:
                high_issues += count
            
            # Get examples (first 3 URLs)
            examples = []
            for change in actual_changes[:3]:
                url = change.get('url', change.get('page_url', 'Unknown URL'))
                examples.append(url)
            
            categories.append(IssueCategory(
                name=category_name,
                count=count,
                severity=severity,
                description=description,
                examples=examples
            ))
        
        # Sort categories by severity (Critical first)
        severity_order = {
            IssueSeverity.CRITICAL: 0,
            IssueSeverity.HIGH: 1,
            IssueSeverity.MEDIUM: 2,
            IssueSeverity.LOW: 3,
            IssueSeverity.INFO: 4
        }
        categories.sort(key=lambda x: severity_order[x.severity])
        
        return {
            'total_issues': total_issues,
            'critical_issues': critical_issues,
            'high_issues': high_issues,
            'categories': categories,
            'migration_status': self._determine_migration_status(total_issues, critical_issues, high_issues),
            'recommendations': self._generate_recommendations(categories)
        }
    
    def _determine_migration_status(self, total: int, critical: int, high: int) -> Dict[str, Any]:
        """Determine overall migration status based on issues found"""
        
        if total == 0:
            return {
                'status': 'SUCCESS',
                'emoji': '✅',
                'message': 'Migration appears successful - no issues detected!'
            }
        elif critical > 0:
            return {
                'status': 'CRITICAL_ISSUES',
                'emoji': '🔴',
                'message': f'Migration has critical issues that need immediate attention ({critical} critical)'
            }
        elif high > 0:
            return {
                'status': 'HIGH_PRIORITY_ISSUES',
                'emoji': '🟠',
                'message': f'Migration has high-priority issues that should be reviewed ({high} high priority)'
            }
        else:
            return {
                'status': 'MINOR_ISSUES',
                'emoji': '🟡',
                'message': 'Migration has minor issues - review recommended but not critical'
            }
    
    def _generate_recommendations(self, categories: List[IssueCategory]) -> List[str]:
        """Generate actionable recommendations based on issues found"""
        recommendations = []
        
        # Priority-based recommendations with specific actions
        for category in categories:
            if category.severity == IssueSeverity.CRITICAL:
                if 'redirect' in category.name:
                    recommendations.append(f"🔴 URGENT: Fix {category.count} redirect issues immediately")
                    recommendations.append("   → Check redirect rules in .htaccess or server config")
                    recommendations.append("   → Verify destination URLs are accessible")
                    recommendations.append("   → Test redirect chains don't exceed 3 hops")
                elif 'response_code' in category.name:
                    recommendations.append(f"🔴 URGENT: Resolve {category.count} HTTP status code issues")
                    recommendations.append("   → Fix 404 errors by restoring missing pages")
                    recommendations.append("   → Resolve 500 errors by checking server logs")
                    recommendations.append("   → Verify SSL certificates for HTTPS issues")
                elif 'url_structure' in category.name:
                    recommendations.append(f"🔴 URGENT: Address {category.count} URL structure changes")
                    recommendations.append("   → Implement redirects for changed URLs")
                    recommendations.append("   → Update internal links to new structure")
                    recommendations.append("   → Submit updated sitemap to search engines")
            
            elif category.severity == IssueSeverity.HIGH:
                if 'meta_title' in category.name:
                    recommendations.append(f"🟠 HIGH: Review {category.count} title changes for SEO impact")
                    recommendations.append("   → Ensure titles remain under 60 characters")
                    recommendations.append("   → Verify primary keywords are preserved")
                    recommendations.append("   → Check for duplicate titles across pages")
                elif 'canonical' in category.name:
                    recommendations.append(f"🟠 HIGH: Fix {category.count} canonical URL issues")
                    recommendations.append("   → Ensure canonical tags point to correct URLs")
                    recommendations.append("   → Remove self-referencing canonical conflicts")
            
            elif category.severity == IssueSeverity.MEDIUM:
                if 'meta_description' in category.name:
                    recommendations.append(f"🟡 MEDIUM: Review {category.count} meta description changes")
                    recommendations.append("   → Keep descriptions between 150-160 characters")
                    recommendations.append("   → Ensure descriptions are unique and compelling")
                elif 'schema' in category.name:
                    recommendations.append(f"🟡 MEDIUM: Validate {category.count} schema markup changes")
                    recommendations.append("   → Test structured data with Google's Rich Results Test")
                    recommendations.append("   → Ensure schema types match content accurately")
        
        # General recommendations based on overall status
        if any(cat.severity == IssueSeverity.CRITICAL for cat in categories):
            recommendations.append("\n🚨 IMMEDIATE ACTIONS REQUIRED:")
            recommendations.append("   → Stop migration rollout until critical issues are resolved")
            recommendations.append("   → Create rollback plan if issues cannot be fixed quickly")
            recommendations.append("   → Monitor search rankings and traffic closely")
        
        elif any(cat.severity == IssueSeverity.HIGH for cat in categories):
            recommendations.append("\n⚠️  POST-MIGRATION MONITORING:")
            recommendations.append("   → Set up alerts for 404 errors and traffic drops")
            recommendations.append("   → Monitor search console for crawl errors")
            recommendations.append("   → Track keyword rankings for affected pages")
        
        if not recommendations:
            recommendations.append("✅ No critical issues found - migration appears successful!")
            recommendations.append("   → Continue monitoring for 2-4 weeks post-migration")
            recommendations.append("   → Submit updated sitemap to search engines")
            recommendations.append("   → Monitor search console for any new issues")
        
        return recommendations
    
    def print_cli_summary(self, summary: Dict[str, Any]) -> None:
        """Print a comprehensive CLI summary of migration issues"""
        
        print("\n" + "="*80)
        print("📊 MIGRATION ANALYSIS SUMMARY")
        print("="*80)
        
        # Overall status
        status = summary['migration_status']
        print(f"\n{status['emoji']} OVERALL STATUS: {status['status']}")
        print(f"   {status['message']}")
        
        # Issue breakdown
        total = summary['total_issues']
        critical = summary['critical_issues']
        high = summary['high_issues']
        
        print(f"\n📈 ISSUE BREAKDOWN:")
        print(f"   • Total Issues Found: {total}")
        if critical > 0:
            print(f"   • 🔴 Critical Issues: {critical}")
        if high > 0:
            print(f"   • 🟠 High Priority: {high}")
        if total - critical - high > 0:
            print(f"   • 🟡 Medium/Low Priority: {total - critical - high}")
        
        # Category details
        if summary['categories']:
            print(f"\n🔍 ISSUES BY CATEGORY:")
            for category in summary['categories']:
                print(f"   {category.severity.value}: {category.count} {category.description}")
                if category.examples:
                    print(f"      Examples: {', '.join(category.examples[:2])}{'...' if len(category.examples) > 2 else ''}")
        
        # Recommendations
        print(f"\n💡 RECOMMENDATIONS:")
        for rec in summary['recommendations']:
            print(f"   {rec}")
        
        print("\n" + "="*80)
    
    def print_change_detection_summary(self, changes: Dict[str, List[Dict]], total_changes: int) -> None:
        """Print change detection summary to CLI"""
        summary = self.generate_summary(changes, "detect-changes")
        self.print_cli_summary(summary)
    
    def print_redirect_validation_summary(self, validation_result: Dict[str, Any]) -> None:
        """Print redirect validation summary to CLI"""
        summary = self.generate_redirect_summary(validation_result)
        self.print_redirect_summary(summary)
    
    def generate_redirect_summary(self, validation_result) -> Dict[str, Any]:
        """Generate summary for redirect validation results"""
        
        total_redirects = validation_result.total_redirects
        successful_imports = validation_result.successful_imports
        failed_imports = validation_result.failed_imports
        broken_redirects = len(validation_result.broken_redirects)
        
        # Determine status
        if failed_imports == 0 and broken_redirects == 0:
            status = {
                'status': 'SUCCESS',
                'emoji': '✅',
                'message': 'All redirects imported successfully and working properly!'
            }
        elif failed_imports > 0:
            status = {
                'status': 'CRITICAL_ISSUES',
                'emoji': '🔴',
                'message': f'Critical: {failed_imports} redirects failed to import!'
            }
        elif broken_redirects > 0:
            status = {
                'status': 'BROKEN_REDIRECTS',
                'emoji': '🟠',
                'message': f'Warning: {broken_redirects} redirects are broken and need fixing!'
            }
        else:
            status = {
                'status': 'SUCCESS',
                'emoji': '✅',
                'message': 'All redirects working correctly!'
            }
        
        # Generate recommendations
        recommendations = []
        if failed_imports > 0:
            recommendations.append(f"🔴 URGENT: Fix {failed_imports} failed redirect imports")
            recommendations.append("   → Review migration process and redirect rules")
            recommendations.append("   → Check server configuration files (.htaccess, nginx.conf)")
        
        if broken_redirects > 0:
            recommendations.append(f"🟠 HIGH: Fix {broken_redirects} broken redirects")
            recommendations.append("   → Test redirect chains and fix destination URLs")
            recommendations.append("   → Verify target pages are accessible")
        
        if len(validation_result.redirect_chains) > 0:
            recommendations.append("🟡 MEDIUM: Optimize redirect chains")
            recommendations.append("   → Reduce chain length to improve performance")
        
        if not recommendations:
            recommendations.append("✅ All redirects working perfectly!")
            recommendations.append("   → Continue monitoring for any new issues")
        
        return {
            'total_redirects': total_redirects,
            'successful_imports': successful_imports,
            'failed_imports': failed_imports,
            'broken_redirects': broken_redirects,
            'success_rate': f"{(successful_imports / total_redirects * 100):.1f}%" if total_redirects > 0 else "0.0%",
            'migration_status': status,
            'recommendations': recommendations
        }
    
    def print_redirect_summary(self, summary: Dict[str, Any]) -> None:
        """Print redirect validation summary"""
        
        print("\n" + "="*60)
        print("🔄 REDIRECT VALIDATION SUMMARY")
        print("="*60)
        
        status = summary['migration_status']
        print(f"\n{status['emoji']} STATUS: {status['status']}")
        print(f"   {status['message']}")
        
        print(f"\n📊 REDIRECT STATISTICS:")
        print(f"   • Total Redirects in Baseline: {summary['total_redirects']}")
        print(f"   • Successfully Imported: {summary['successful_imports']}")
        print(f"   • Failed Imports: {summary['failed_imports']}")
        print(f"   • Broken Redirects: {summary['broken_redirects']}")
        print(f"   • Success Rate: {summary['success_rate']}")
        
        print("\n" + "="*60)