"""
Redirect Import Validation Module
Ensures all redirects were imported successfully during migration
"""

import pandas as pd
import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from urllib.parse import urlparse
import requests
from datetime import datetime

@dataclass
class RedirectValidationResult:
    """Result of redirect validation"""
    total_redirects: int
    successful_imports: int
    failed_imports: int
    missing_redirects: List[str]
    broken_redirects: List[Dict[str, Any]]
    redirect_chains: List[Dict[str, Any]]
    status_code_mismatches: List[Dict[str, Any]]
    validation_timestamp: str

class RedirectValidator:
    """Validates redirect imports and functionality"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.config.get('user_agent', 'SEO-QA-Checker-RedirectValidator/1.0')
        })
        
    def validate_redirect_import(self, baseline_dir: str, validation_dir: str) -> RedirectValidationResult:
        """
        Comprehensive validation of redirect imports
        
        Args:
            baseline_dir: Directory containing baseline Screaming Frog exports
            validation_dir: Directory containing post-migration Screaming Frog exports
            
        Returns:
            RedirectValidationResult with detailed validation results
        """
        baseline_path = Path(baseline_dir)
        validation_path = Path(validation_dir)
        
        self.logger.info(f"Validating redirect imports between {baseline_path} and {validation_path}")
        
        # Load redirect data
        baseline_redirects = self._load_redirects(baseline_path)
        validation_redirects = self._load_redirects(validation_path)
        
        # Perform validation checks
        missing_redirects = self._find_missing_redirects(baseline_redirects, validation_redirects)
        broken_redirects = self._check_broken_redirects(validation_redirects)
        redirect_chains = self._analyze_redirect_chains(validation_redirects)
        status_mismatches = self._check_status_code_changes(baseline_redirects, validation_redirects)
        
        # Calculate statistics
        total_baseline = len(baseline_redirects)
        total_validation = len(validation_redirects)
        successful_imports = total_validation - len(missing_redirects)
        failed_imports = len(missing_redirects)
        
        result = RedirectValidationResult(
            total_redirects=total_baseline,
            successful_imports=successful_imports,
            failed_imports=failed_imports,
            missing_redirects=missing_redirects,
            broken_redirects=broken_redirects,
            redirect_chains=redirect_chains,
            status_code_mismatches=status_mismatches,
            validation_timestamp=datetime.now().isoformat()
        )
        
        self.logger.info(f"Redirect validation completed: {successful_imports}/{total_baseline} redirects imported successfully")
        
        return result
    
    def _load_redirects(self, scan_dir: Path) -> Dict[str, Dict[str, Any]]:
        """Load redirects from Screaming Frog CSV export"""
        redirects = {}
        
        # Try different possible redirect file names
        possible_files = [
            'response_codes_all.csv',
            'internal_all.csv',
            'redirects.csv',
            'redirect_chains_all.csv'
        ]
        
        for filename in possible_files:
            redirect_file = scan_dir / filename
            
            if not redirect_file.exists():
                continue
            
            try:
                df = pd.read_csv(redirect_file, encoding='utf-8')
                
                # Look for redirect-related columns
                if 'Status Code' in df.columns and 'Address' in df.columns:
                    redirect_df = df[df['Status Code'].astype(str).str.startswith(('301', '302', '303', '307', '308'))]
                    
                    for _, row in redirect_df.iterrows():
                        source_url = str(row.get('Address', '')).strip()
                        target_url = str(row.get('Redirect URL', '')).strip()
                        
                        # Skip if no actual redirect
                        if target_url in ['nan', '', source_url]:
                            continue
                        
                        redirects[source_url] = {
                            'target_url': target_url,
                            'redirect_type': row.get('Redirect Type', ''),
                            'status_code': row.get('Status Code', ''),
                            'chain_length': row.get('Redirect Chain Length', 1),
                            'redirect_uri': row.get('Redirect URI', ''),
                            'final_destination': row.get('Final Destination', target_url),
                            'source_file': filename
                        }
                    
                    if len(redirect_df) > 0:
                        self.logger.info(f"Found {len(redirect_df)} redirects in {filename}")
                        break
                        
            except Exception as e:
                self.logger.warning(f"Error reading {redirect_file}: {e}")
                continue
        
        if not redirects:
            self.logger.warning(f"No redirects found in any files in {scan_dir}")
        
        return redirects
    
    def _find_missing_redirects(self, baseline_redirects: Dict, validation_redirects: Dict) -> List[str]:
        """Find redirects that exist in baseline but missing in validation"""
        baseline_urls = set(baseline_redirects.keys())
        validation_urls = set(validation_redirects.keys())
        
        missing_urls = baseline_urls - validation_urls
        return list(missing_urls)
    
    def _check_broken_redirects(self, redirects: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Check for broken redirects by testing HTTP responses"""
        broken_redirects = []
        
        for source_url, redirect_info in redirects.items():
            try:
                # Test the redirect chain
                response = self.session.head(source_url, allow_redirects=True, timeout=10)
                
                # Check if redirect is working
                if response.status_code >= 400:
                    broken_redirects.append({
                        'source_url': source_url,
                        'target_url': redirect_info['target_url'],
                        'expected_status': redirect_info['status_code'],
                        'actual_status': response.status_code,
                        'error': f'HTTP {response.status_code}'
                    })
                
                # Check if final destination matches expected
                final_url = response.url
                expected_final = redirect_info.get('final_destination', redirect_info['target_url'])
                
                if final_url != expected_final:
                    broken_redirects.append({
                        'source_url': source_url,
                        'target_url': redirect_info['target_url'],
                        'expected_final': expected_final,
                        'actual_final': final_url,
                        'error': 'Final destination mismatch'
                    })
                    
            except requests.RequestException as e:
                broken_redirects.append({
                    'source_url': source_url,
                    'target_url': redirect_info['target_url'],
                    'error': f'Request failed: {str(e)}'
                })
            except Exception as e:
                self.logger.error(f"Error checking redirect {source_url}: {e}")
        
        return broken_redirects
    
    def _analyze_redirect_chains(self, redirects: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Analyze redirect chains for potential issues"""
        chain_issues = []
        max_chain_length = self.config.get('max_redirect_chain_length', 3)
        
        for source_url, redirect_info in redirects.items():
            chain_length = redirect_info.get('chain_length', 1)
            
            # Flag long redirect chains
            if chain_length > max_chain_length:
                chain_issues.append({
                    'source_url': source_url,
                    'target_url': redirect_info['target_url'],
                    'chain_length': chain_length,
                    'issue': f'Chain too long ({chain_length} > {max_chain_length})',
                    'severity': 'warning' if chain_length <= 5 else 'critical'
                })
        
        return chain_issues
    
    def _check_status_code_changes(self, baseline_redirects: Dict, validation_redirects: Dict) -> List[Dict[str, Any]]:
        """Check for redirect status code changes (301 vs 302)"""
        status_mismatches = []
        
        common_urls = set(baseline_redirects.keys()) & set(validation_redirects.keys())
        
        for url in common_urls:
            baseline_status = baseline_redirects[url]['status_code']
            validation_status = validation_redirects[url]['status_code']
            
            if baseline_status != validation_status:
                status_mismatches.append({
                    'url': url,
                    'baseline_status': baseline_status,
                    'validation_status': validation_status,
                    'target_url': validation_redirects[url]['target_url'],
                    'severity': 'warning' if abs(int(baseline_status) - int(validation_status)) <= 1 else 'critical'
                })
        
        return status_mismatches
    
    def generate_redirect_validation_report(self, result: RedirectValidationResult, output_file: str) -> bool:
        """Generate a comprehensive redirect validation report"""
        try:
            report_data = {
                'validation_summary': {
                    'timestamp': result.validation_timestamp,
                    'total_redirects': result.total_redirects,
                    'successful_imports': result.successful_imports,
                    'failed_imports': result.failed_imports,
                    'success_rate': f"{(result.successful_imports / result.total_redirects * 100):.1f}%" if result.total_redirects > 0 else "0%"
                },
                'missing_redirects': result.missing_redirects,
                'broken_redirects': result.broken_redirects,
                'redirect_chains': result.redirect_chains,
                'status_code_mismatches': result.status_code_mismatches,
                'recommendations': self._generate_recommendations(result)
            }
            
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(report_data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Redirect validation report saved to: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error generating redirect validation report: {e}")
            return False
    
    def _generate_recommendations(self, result: RedirectValidationResult) -> List[str]:
        """Generate actionable recommendations based on validation results"""
        recommendations = []
        
        if result.failed_imports > 0:
            recommendations.append(f"❌ {result.failed_imports} redirects were not imported. Review migration process.")
        
        if result.broken_redirects:
            recommendations.append(f"🔧 {len(result.broken_redirects)} redirects are broken and need fixing.")
        
        if result.redirect_chains:
            long_chains = [c for c in result.redirect_chains if c['severity'] == 'critical']
            if long_chains:
                recommendations.append(f"⚠️ {len(long_chains)} redirect chains are too long and should be shortened.")
        
        if result.status_code_mismatches:
            critical_mismatches = [m for m in result.status_code_mismatches if m['severity'] == 'critical']
            if critical_mismatches:
                recommendations.append(f"🔄 {len(critical_mismatches)} redirects have significant status code changes.")
        
        if not recommendations:
            recommendations.append("✅ All redirects imported successfully with no issues detected.")
        
        return recommendations
    
    def print_validation_summary(self, result: RedirectValidationResult):
        """Print a formatted summary of redirect validation results"""
        print("\n" + "="*60)
        print("🔄 REDIRECT IMPORT VALIDATION RESULTS")
        print("="*60)
        
        # Summary statistics
        success_rate = (result.successful_imports / result.total_redirects * 100) if result.total_redirects > 0 else 0
        
        print(f"📊 Total Redirects in Baseline: {result.total_redirects}")
        print(f"✅ Successfully Imported: {result.successful_imports}")
        print(f"❌ Failed Imports: {result.failed_imports}")
        print(f"📈 Success Rate: {success_rate:.1f}%")
        
        # Detailed issues
        if result.missing_redirects:
            print(f"\n❌ Missing Redirects ({len(result.missing_redirects)}):")
            for url in result.missing_redirects[:5]:  # Show first 5
                print(f"   • {url}")
            if len(result.missing_redirects) > 5:
                print(f"   ... and {len(result.missing_redirects) - 5} more")
        
        if result.broken_redirects:
            print(f"\n🔧 Broken Redirects ({len(result.broken_redirects)}):")
            for redirect in result.broken_redirects[:3]:  # Show first 3
                print(f"   • {redirect['source_url']} → {redirect.get('error', 'Unknown error')}")
            if len(result.broken_redirects) > 3:
                print(f"   ... and {len(result.broken_redirects) - 3} more")
        
        if result.redirect_chains:
            critical_chains = [c for c in result.redirect_chains if c['severity'] == 'critical']
            if critical_chains:
                print(f"\n⚠️ Long Redirect Chains ({len(critical_chains)}):")
                for chain in critical_chains[:3]:
                    print(f"   • {chain['source_url']} ({chain['chain_length']} hops)")
        
        # Recommendations
        print(f"\n💡 Recommendations:")
        recommendations = self._generate_recommendations(result)
        for rec in recommendations:
            print(f"   {rec}")
        
        print("="*60)