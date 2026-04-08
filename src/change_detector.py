"""
Pure Change Detection Module for SEO Migration Analysis
Compares Screaming Frog baseline vs post-migration scans and detects changes without recommendations
"""

import pandas as pd
import json
import logging
import csv
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from urllib.parse import urlparse
import difflib
import re
import unicodedata

@dataclass
class ChangeDetected:
    """Represents a detected change between baseline and current scan"""
    change_type: str  # 'meta_title', 'url_structure', 'alt_text', 'redirect_chain', 'sitemap', 'response_code'
    url: str
    baseline_value: Any
    current_value: Any
    page_url: str = ""  # For images/elements that belong to a page
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class PureChangeDetector:
    """Pure change detection without recommendations - focuses on Screaming Frog data comparison"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
    
    def _normalize_text(self, text: str) -> str:
        """Normalize text to reduce false positives from whitespace and encoding differences"""
        if not text or pd.isna(text):
            return ""
        
        # Convert to string and normalize unicode
        text = str(text)
        text = unicodedata.normalize('NFKC', text)
        
        # Normalize whitespace - replace multiple spaces/tabs/newlines with single space
        text = re.sub(r'\s+', ' ', text)
        
        # Strip leading/trailing whitespace
        text = text.strip()
        
        return text
    
    def _is_significant_change(self, baseline: str, current: str, threshold: float = 0.80, change_type: str = 'default') -> bool:
        """Check if the change is significant enough to report (reduces minor false positives)"""
        baseline_norm = self._normalize_text(baseline)
        current_norm = self._normalize_text(current)

        if baseline_norm == current_norm:
            return False

        # Use different thresholds based on content type
        if change_type in ['meta_title', 'page_title']:
            # More sensitive for titles - detect changes with 70% similarity or less
            threshold = 0.70
        elif change_type in ['meta_description']:
            # More sensitive for meta descriptions - detect changes with 75% similarity or less
            threshold = 0.75
        elif change_type in ['alt_text']:
            # Even more sensitive for alt text - detect changes with 60% similarity or less
            threshold = 0.60

        # Use difflib to calculate similarity ratio
        similarity = difflib.SequenceMatcher(None, baseline_norm, current_norm).ratio()

        is_significant = similarity < threshold

        # Debug logging for troubleshooting
        self.logger.debug(f"Change analysis for {change_type}: similarity={similarity:.3f}, threshold={threshold:.3f}, significant={is_significant}")
        if is_significant:
            self.logger.debug(f"  Baseline: '{baseline_norm[:100]}{'...' if len(baseline_norm) > 100 else ''}'")
            self.logger.debug(f"  Current:  '{current_norm[:100]}{'...' if len(current_norm) > 100 else ''}'")

        # If similarity is above threshold, consider it insignificant
        return is_significant
        
    def detect_changes(self, baseline_dir: str, validation_dir: str) -> Dict[str, List[Dict]]:
        """
        Main method to detect changes between baseline and validation Screaming Frog exports
        Returns changes organized by category
        """
        baseline_path = Path(baseline_dir)
        validation_path = Path(validation_dir)
        
        self.logger.info(f"Detecting changes between {baseline_path} and {validation_path}")
        
        # Get all changes
        all_changes = self.compare_screaming_frog_exports(baseline_path, validation_path)
        
        # Group changes by type for organized output
        changes_by_category = {
            'meta_titles': [],
            'meta_descriptions': [],
            'url_structure': [],
            'alt_text': [],
            'redirect_chains': [],
            'response_codes': [],
            'sitemaps': [],
            'scan_coverage': []
        }
        
        # Categorize changes
        for change in all_changes:
            change_dict = change.to_dict()
            change_type = change.change_type
            
            if 'title' in change_type:
                changes_by_category['meta_titles'].append(change_dict)
            elif 'meta_description' in change_type:
                changes_by_category['meta_descriptions'].append(change_dict)
            elif change_type in ['url_structure', 'url_changed', 'url_missing', 'url_new']:
                changes_by_category['url_structure'].append(change_dict)
            elif change_type in ['alt_text', 'image_alt_text']:
                changes_by_category['alt_text'].append(change_dict)
            elif 'redirect' in change_type:
                changes_by_category['redirect_chains'].append(change_dict)
            elif change_type in ['response_code', 'status_code_changed']:
                changes_by_category['response_codes'].append(change_dict)
            elif change_type in ['sitemap', 'sitemap_changed']:
                changes_by_category['sitemaps'].append(change_dict)
            elif change_type in ['scan_count_changed']:
                changes_by_category['scan_coverage'].append(change_dict)
        
        return changes_by_category
    
    def export_changes(self, changes: Dict[str, List[Dict]], output_dir: str, filter_unchanged: bool = False) -> str:
        """
        Export changes to both CSV and JSON formats
        Returns the path to the main export file
        
        Args:
            changes: Dictionary of detected changes by category
            output_dir: Directory to save the reports
            filter_unchanged: If True, exclude unchanged items from the reports
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Filter out unchanged items if requested
        if filter_unchanged:
            filtered_changes = {}
            for category, category_changes in changes.items():
                filtered_category_changes = [
                    change for change in category_changes 
                    if not change['change_type'].endswith('_unchanged')
                ]
                if filtered_category_changes:  # Only include categories with actual changes
                    filtered_changes[category] = filtered_category_changes
            changes = filtered_changes
        
        # Export to JSON (detailed format)
        json_file = output_path / f'changes_detected_{timestamp}.json'
        json_export = {
            'timestamp': datetime.now().isoformat(),
            'summary': {
                'total_changes': sum(len(category_changes) for category_changes in changes.values()),
                'categories': {category: len(category_changes) for category, category_changes in changes.items() if category_changes}
            },
            'changes': changes
        }
        
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(json_export, f, indent=2, ensure_ascii=False)
        
        # Export to CSV (flat format for easy analysis)
        csv_file = output_path / f'changes_detected_{timestamp}.csv'
        
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Category', 'Change Type', 'URL', 'Page URL', 'Before', 'After', 'Description'])
            
            for category, category_changes in changes.items():
                for change in category_changes:
                    description = f"{change['change_type'].replace('_', ' ').title()}"
                    if change.get('baseline_value') and change.get('current_value'):
                        if change['baseline_value'] != change['current_value']:
                            description += f" changed"
                    
                    writer.writerow([
                        category.replace('_', ' ').title(),
                        change['change_type'],
                        change.get('url', ''),
                        change.get('page_url', ''),
                        change.get('baseline_value', ''),
                        change.get('current_value', ''),
                        description
                    ])
        
        filter_note = " (filtered - changes only)" if filter_unchanged else " (complete - including unchanged)"
        self.logger.info(f"Changes exported to {json_file} and {csv_file}{filter_note}")
        return str(json_file)
    
    def compare_screaming_frog_exports(self, baseline_dir: Path, validation_dir: Path) -> List[ChangeDetected]:
        """Compare Screaming Frog CSV exports between baseline and validation"""
        changes = []
        
        # Compare internal HTML files
        changes.extend(self._compare_internal_html(baseline_dir, validation_dir))
        
        # Compare redirects
        changes.extend(self._compare_redirects(baseline_dir, validation_dir))
        
        # Compare images
        changes.extend(self._compare_images(baseline_dir, validation_dir))
        
        # Compare sitemaps
        changes.extend(self._compare_sitemaps(baseline_dir, validation_dir))
        
        return changes
    
    def _compare_internal_html(self, baseline_dir: Path, validation_dir: Path) -> List[ChangeDetected]:
        """Compare internal HTML files for meta titles and descriptions"""
        changes = []
        
        # Compare page titles
        changes.extend(self._compare_page_titles(baseline_dir, validation_dir))
        
        # Compare meta descriptions  
        changes.extend(self._compare_meta_descriptions(baseline_dir, validation_dir))
        
        # Compare internal all for URL structure changes
        changes.extend(self._compare_internal_all(baseline_dir, validation_dir))
        
        return changes
    
    def _compare_internal_all(self, baseline_dir: Path, validation_dir: Path) -> List[ChangeDetected]:
        """Compare internal_all.csv files for URL structure changes"""
        changes = []
        
        baseline_file = baseline_dir / "internal_all.csv"
        validation_file = validation_dir / "internal_all.csv"
        
        if not baseline_file.exists() or not validation_file.exists():
            return changes
        
        try:
            baseline_df = pd.read_csv(baseline_file, encoding='utf-8')
            validation_df = pd.read_csv(validation_file, encoding='utf-8')
            
            baseline_urls = set(baseline_df['Address'].tolist()) if 'Address' in baseline_df.columns else set()
            validation_urls = set(validation_df['Address'].tolist()) if 'Address' in validation_df.columns else set()
            
            # Missing URLs (existed in baseline, not in validation)
            missing_urls = baseline_urls - validation_urls
            for url in missing_urls:
                changes.append(ChangeDetected(
                    change_type='url_missing',
                    url=url,
                    baseline_value='exists',
                    current_value='missing'
                ))
            
            # New URLs (exist in validation, not in baseline)
            new_urls = validation_urls - baseline_urls
            for url in new_urls:
                changes.append(ChangeDetected(
                    change_type='url_new',
                    url=url,
                    baseline_value='missing',
                    current_value='exists'
                ))
                
        except Exception as e:
            self.logger.error(f"Error comparing internal_all.csv: {e}")
        
        return changes
    
    def _compare_page_titles(self, baseline_dir: Path, validation_dir: Path) -> List[ChangeDetected]:
        """Compare page_titles.csv files for meta title changes - includes ALL pages"""
        changes = []
        
        # Try different possible file names for page titles
        possible_names = ["page_titles_all.csv", "page_titles_all_1.csv", "page_titles.csv"]
        
        baseline_file = None
        validation_file = None
        
        # Find baseline file
        for name in possible_names:
            if (baseline_dir / name).exists():
                baseline_file = baseline_dir / name
                break
        
        # Find validation file
        for name in possible_names:
            if (validation_dir / name).exists():
                validation_file = validation_dir / name
                break
        
        if not baseline_file or not validation_file:
            self.logger.warning(f"Page titles files not found - baseline: {baseline_file}, validation: {validation_file}")
            return changes
        
        try:
            baseline_df = pd.read_csv(baseline_file, encoding='utf-8')
            validation_df = pd.read_csv(validation_file, encoding='utf-8')
            
            # Create URL-based lookups
            baseline_titles = {}
            validation_titles = {}
            
            if 'Address' in baseline_df.columns and 'Title 1' in baseline_df.columns:
                baseline_titles = dict(zip(baseline_df['Address'], baseline_df['Title 1']))
            
            if 'Address' in validation_df.columns and 'Title 1' in validation_df.columns:
                validation_titles = dict(zip(validation_df['Address'], validation_df['Title 1']))
            
            # Get all unique URLs from both datasets
            all_urls = set(baseline_titles.keys()) | set(validation_titles.keys())
            
            for url in all_urls:
                baseline_title = self._normalize_text(baseline_titles.get(url, '')) if url in baseline_titles else ''
                validation_title = self._normalize_text(validation_titles.get(url, '')) if url in validation_titles else ''
                
                # Get original values for reporting (non-normalized)
                baseline_title_orig = str(baseline_titles.get(url, '')).strip() if url in baseline_titles else ''
                validation_title_orig = str(validation_titles.get(url, '')).strip() if url in validation_titles else ''
                
                # Determine change type and status
                if url not in baseline_titles:
                    # New page
                    changes.append(ChangeDetected(
                        change_type='page_title_new',
                        url=url,
                        baseline_value="[NEW PAGE]",
                        current_value=validation_title_orig
                    ))
                elif url not in validation_titles:
                    # Removed page
                    changes.append(ChangeDetected(
                        change_type='page_title_removed',
                        url=url,
                        baseline_value=baseline_title_orig,
                        current_value="[REMOVED PAGE]"
                    ))
                elif baseline_title != validation_title and self._is_significant_change(baseline_title_orig, validation_title_orig, change_type='page_title'):
                    # Changed page (only if significant change)
                    changes.append(ChangeDetected(
                        change_type='page_title_changed',
                        url=url,
                        baseline_value=baseline_title_orig,
                        current_value=validation_title_orig
                    ))
                else:
                    # Unchanged page (including insignificant changes)
                    changes.append(ChangeDetected(
                        change_type='page_title_unchanged',
                        url=url,
                        baseline_value=baseline_title_orig,
                        current_value=validation_title_orig
                    ))
                    
        except Exception as e:
            self.logger.error(f"Error comparing page titles: {e}")
        
        return changes
    
    def _compare_meta_descriptions(self, baseline_dir: Path, validation_dir: Path) -> List[ChangeDetected]:
        """Compare meta_description.csv files for meta description changes - includes ALL pages"""
        changes = []
        
        # Try different possible file names for meta descriptions
        possible_names = ["meta_description_all.csv", "meta_descriptions_all.csv", "meta_description.csv"]
        
        baseline_file = None
        validation_file = None
        
        # Find baseline file
        for name in possible_names:
            if (baseline_dir / name).exists():
                baseline_file = baseline_dir / name
                break
        
        # Find validation file
        for name in possible_names:
            if (validation_dir / name).exists():
                validation_file = validation_dir / name
                break
        
        if not baseline_file or not validation_file:
            self.logger.warning(f"Meta description files not found - baseline: {baseline_file}, validation: {validation_file}")
            return changes
        
        try:
            baseline_df = pd.read_csv(baseline_file, encoding='utf-8')
            validation_df = pd.read_csv(validation_file, encoding='utf-8')
            
            # Create URL-based lookups
            baseline_descriptions = {}
            validation_descriptions = {}
            
            if 'Address' in baseline_df.columns and 'Meta Description 1' in baseline_df.columns:
                baseline_descriptions = dict(zip(baseline_df['Address'], baseline_df['Meta Description 1']))
            
            if 'Address' in validation_df.columns and 'Meta Description 1' in validation_df.columns:
                validation_descriptions = dict(zip(validation_df['Address'], validation_df['Meta Description 1']))
            
            # Get all unique URLs from both datasets
            all_urls = set(baseline_descriptions.keys()) | set(validation_descriptions.keys())
            
            for url in all_urls:
                baseline_desc = self._normalize_text(baseline_descriptions.get(url, '')) if url in baseline_descriptions and pd.notna(baseline_descriptions.get(url)) else ""
                validation_desc = self._normalize_text(validation_descriptions.get(url, '')) if url in validation_descriptions and pd.notna(validation_descriptions.get(url)) else ""
                
                # Get original values for reporting (non-normalized)
                baseline_desc_orig = str(baseline_descriptions.get(url, '')).strip() if url in baseline_descriptions and pd.notna(baseline_descriptions.get(url)) else ""
                validation_desc_orig = str(validation_descriptions.get(url, '')).strip() if url in validation_descriptions and pd.notna(validation_descriptions.get(url)) else ""
                
                # Determine change type and status
                if url not in baseline_descriptions:
                    # New page
                    changes.append(ChangeDetected(
                        change_type='meta_description_new',
                        url=url,
                        baseline_value="[NEW PAGE]",
                        current_value=validation_desc_orig
                    ))
                elif url not in validation_descriptions:
                    # Removed page
                    changes.append(ChangeDetected(
                        change_type='meta_description_removed',
                        url=url,
                        baseline_value=baseline_desc_orig,
                        current_value="[REMOVED PAGE]"
                    ))
                elif baseline_desc != validation_desc and self._is_significant_change(baseline_desc_orig, validation_desc_orig, change_type='meta_description'):
                    # Changed page (only if significant change)
                    changes.append(ChangeDetected(
                        change_type='meta_description_changed',
                        url=url,
                        baseline_value=baseline_desc_orig,
                        current_value=validation_desc_orig
                    ))
                else:
                    # Unchanged page (including insignificant changes)
                    changes.append(ChangeDetected(
                        change_type='meta_description_unchanged',
                        url=url,
                        baseline_value=baseline_desc_orig,
                        current_value=validation_desc_orig
                    ))
                    
        except Exception as e:
            self.logger.error(f"Error comparing meta descriptions: {e}")
        
        return changes
    
    def _compare_images(self, baseline_dir: Path, validation_dir: Path) -> List[ChangeDetected]:
        """Compare images.csv files for alt text and image changes"""
        changes = []
        
        # Try different possible file names for images
        possible_names = ["images_all.csv", "images.csv", "image_all.csv"]
        
        baseline_file = None
        validation_file = None
        
        # Find baseline file
        for name in possible_names:
            if (baseline_dir / name).exists():
                baseline_file = baseline_dir / name
                break
        
        # Find validation file
        for name in possible_names:
            if (validation_dir / name).exists():
                validation_file = validation_dir / name
                break
        
        if not baseline_file or not validation_file:
            self.logger.warning(f"Images files not found - baseline: {baseline_file}, validation: {validation_file}")
            return changes
        
        try:
            baseline_df = pd.read_csv(baseline_file, encoding='utf-8')
            validation_df = pd.read_csv(validation_file, encoding='utf-8')
            
            # Create image URL-based lookups
            baseline_images = {}
            validation_images = {}
            
            if 'Address' in baseline_df.columns and 'Alt Text' in baseline_df.columns:
                for _, row in baseline_df.iterrows():
                    alt_text = str(row['Alt Text']).strip() if pd.notna(row['Alt Text']) else ""
                    baseline_images[row['Address']] = {
                        'alt_text': alt_text,
                        'page_url': row.get('Source', '')
                    }
            
            if 'Address' in validation_df.columns and 'Alt Text' in validation_df.columns:
                for _, row in validation_df.iterrows():
                    alt_text = str(row['Alt Text']).strip() if pd.notna(row['Alt Text']) else ""
                    validation_images[row['Address']] = {
                        'alt_text': alt_text,
                        'page_url': row.get('Source', '')
                    }
            
            # Compare alt text for common images
            common_images = set(baseline_images.keys()) & set(validation_images.keys())
            
            for img_url in common_images:
                baseline_alt = baseline_images[img_url]['alt_text']
                validation_alt = validation_images[img_url]['alt_text']
                
                if baseline_alt != validation_alt and self._is_significant_change(baseline_alt, validation_alt, change_type='alt_text'):
                    changes.append(ChangeDetected(
                        change_type='alt_text',
                        url=img_url,
                        baseline_value=baseline_alt,
                        current_value=validation_alt,
                        page_url=baseline_images[img_url]['page_url']
                    ))
            
            # Check for new images in validation
            new_images = set(validation_images.keys()) - set(baseline_images.keys())
            for img_url in new_images:
                changes.append(ChangeDetected(
                    change_type='alt_text',
                    url=img_url,
                    baseline_value='[NEW IMAGE]',
                    current_value=validation_images[img_url]['alt_text'],
                    page_url=validation_images[img_url]['page_url']
                ))
            
            # Check for missing images
            missing_images = set(baseline_images.keys()) - set(validation_images.keys())
            for img_url in missing_images:
                changes.append(ChangeDetected(
                    change_type='alt_text',
                    url=img_url,
                    baseline_value=baseline_images[img_url]['alt_text'],
                    current_value='[REMOVED IMAGE]',
                    page_url=baseline_images[img_url]['page_url']
                ))
                    
        except Exception as e:
            self.logger.error(f"Error comparing images: {e}")
        
        return changes
    
    def _compare_redirects(self, baseline_dir: Path, validation_dir: Path) -> List[ChangeDetected]:
        """Compare redirect data between baseline and validation scans"""
        changes = []
        
        try:
            # Load redirect data from both scans
            baseline_redirects_file = baseline_dir / 'redirect_chains_all.csv'
            validation_redirects_file = validation_dir / 'redirect_chains_all.csv'
            
            if not baseline_redirects_file.exists() or not validation_redirects_file.exists():
                self.logger.warning("Redirect files not found, skipping redirect comparison")
                return changes
            
            baseline_df = pd.read_csv(baseline_redirects_file)
            validation_df = pd.read_csv(validation_redirects_file)
            
            # Create redirect lookups with comprehensive data
            baseline_redirects = {}
            validation_redirects = {}
            
            if 'Address' in baseline_df.columns and 'Redirect URL' in baseline_df.columns:
                for _, row in baseline_df.iterrows():
                    url = str(row['Address']).strip()
                    redirect_url = str(row['Redirect URL']).strip()
                    
                    # Skip if no actual redirect
                    if redirect_url == 'nan' or redirect_url == '' or redirect_url == url:
                        continue
                        
                    baseline_redirects[url] = {
                        'redirect_url': redirect_url,
                        'redirect_type': row.get('Redirect Type', ''),
                        'status_code': row.get('Status Code', ''),
                        'chain_length': row.get('Redirect Chain Length', 1)
                    }
            
            if 'Address' in validation_df.columns and 'Redirect URL' in validation_df.columns:
                for _, row in validation_df.iterrows():
                    url = str(row['Address']).strip()
                    redirect_url = str(row['Redirect URL']).strip()
                    
                    # Skip if no actual redirect
                    if redirect_url == 'nan' or redirect_url == '' or redirect_url == url:
                        continue
                        
                    validation_redirects[url] = {
                        'redirect_url': redirect_url,
                        'redirect_type': row.get('Redirect Type', ''),
                        'status_code': row.get('Status Code', ''),
                        'chain_length': row.get('Redirect Chain Length', 1)
                    }
            
            # Compare redirects for common URLs
            common_urls = set(baseline_redirects.keys()) & set(validation_redirects.keys())
            
            for url in common_urls:
                baseline_redirect = baseline_redirects[url]['redirect_url']
                validation_redirect = validation_redirects[url]['redirect_url']
                
                # Check for redirect target changes
                if baseline_redirect != validation_redirect:
                    changes.append(ChangeDetected(
                        change_type='redirect_target_changed',
                        url=url,
                        baseline_value=baseline_redirect,
                        current_value=validation_redirect
                    ))
                
                # Check for redirect type changes (301 vs 302)
                baseline_type = baseline_redirects[url]['status_code']
                validation_type = validation_redirects[url]['status_code']
                
                if baseline_type != validation_type:
                    changes.append(ChangeDetected(
                        change_type='redirect_type_changed',
                        url=url,
                        baseline_value=f'HTTP {baseline_type}',
                        current_value=f'HTTP {validation_type}'
                    ))
                
                # Check for redirect chain length changes
                baseline_chain_length = baseline_redirects[url].get('chain_length', 1)
                validation_chain_length = validation_redirects[url].get('chain_length', 1)
                
                if baseline_chain_length != validation_chain_length:
                    changes.append(ChangeDetected(
                        change_type='redirect_chain_length_changed',
                        url=url,
                        baseline_value=f'{baseline_chain_length} hops',
                        current_value=f'{validation_chain_length} hops'
                    ))
            
            # Check for new redirects
            new_redirects = set(validation_redirects.keys()) - set(baseline_redirects.keys())
            for url in new_redirects:
                redirect_info = validation_redirects[url]
                changes.append(ChangeDetected(
                    change_type='redirect_new',
                    url=url,
                    baseline_value='no_redirect',
                    current_value=f"{redirect_info['redirect_url']} (HTTP {redirect_info['status_code']})"
                ))
            
            # Check for removed redirects
            removed_redirects = set(baseline_redirects.keys()) - set(validation_redirects.keys())
            for url in removed_redirects:
                redirect_info = baseline_redirects[url]
                changes.append(ChangeDetected(
                    change_type='redirect_removed',
                    url=url,
                    baseline_value=f"{redirect_info['redirect_url']} (HTTP {redirect_info['status_code']})",
                    current_value='no_redirect'
                ))
            
            # Detect potential redirect loops and long chains in validation data
            max_chain_length = self.config.get('redirect_chain_max_length', 5)
            for url, redirect_info in validation_redirects.items():
                chain_length = redirect_info.get('chain_length', 1)
                if chain_length > max_chain_length:
                    changes.append(ChangeDetected(
                        change_type='redirect_chain_too_long',
                        url=url,
                        baseline_value='acceptable_chain_length',
                        current_value=f'{chain_length} hops (exceeds max {max_chain_length})'
                    ))
                    
        except Exception as e:
            self.logger.error(f"Error comparing redirects: {e}")
        
        return changes
    
    def _compare_response_codes(self, baseline_dir: Path, validation_dir: Path) -> List[ChangeDetected]:
        """Compare response codes from internal_all.csv"""
        changes = []
        
        baseline_file = baseline_dir / "internal_all.csv"
        validation_file = validation_dir / "internal_all.csv"
        
        if not baseline_file.exists() or not validation_file.exists():
            return changes
        
        try:
            baseline_df = pd.read_csv(baseline_file, encoding='utf-8')
            validation_df = pd.read_csv(validation_file, encoding='utf-8')
            
            # Create response code lookups
            baseline_codes = {}
            validation_codes = {}
            
            if 'Address' in baseline_df.columns and 'Status Code' in baseline_df.columns:
                baseline_codes = dict(zip(baseline_df['Address'], baseline_df['Status Code']))
            
            if 'Address' in validation_df.columns and 'Status Code' in validation_df.columns:
                validation_codes = dict(zip(validation_df['Address'], validation_df['Status Code']))
            
            # Compare response codes for common URLs
            common_urls = set(baseline_codes.keys()) & set(validation_codes.keys())
            
            for url in common_urls:
                baseline_code = baseline_codes[url]
                validation_code = validation_codes[url]
                
                if baseline_code != validation_code:
                    changes.append(ChangeDetected(
                        change_type='response_code',
                        url=url,
                        baseline_value=baseline_code,
                        current_value=validation_code
                    ))
                    
        except Exception as e:
            self.logger.error(f"Error comparing response codes: {e}")
        
        return changes
    
    def _compare_sitemaps(self, baseline_dir: Path, validation_dir: Path) -> List[ChangeDetected]:
        """Compare sitemap data if available"""
        changes = []
        
        # This would need to be implemented based on how sitemap data is stored
        # For now, we'll check if there are any sitemap-related CSV files
        
        baseline_sitemap_files = list(baseline_dir.glob("*sitemap*.csv"))
        validation_sitemap_files = list(validation_dir.glob("*sitemap*.csv"))
        
        baseline_sitemap_names = {f.name for f in baseline_sitemap_files}
        validation_sitemap_names = {f.name for f in validation_sitemap_files}
        
        # Check for new sitemap files
        new_sitemaps = validation_sitemap_names - baseline_sitemap_names
        for sitemap_name in new_sitemaps:
            changes.append(ChangeDetected(
                change_type='sitemap_new',
                url=sitemap_name,
                baseline_value='not_present',
                current_value='present'
            ))
        
        # Check for removed sitemap files
        removed_sitemaps = baseline_sitemap_names - validation_sitemap_names
        for sitemap_name in removed_sitemaps:
            changes.append(ChangeDetected(
                change_type='sitemap_removed',
                url=sitemap_name,
                baseline_value='present',
                current_value='not_present'
            ))
        
        return changes
    
    def _get_scan_count(self, scan_dir: Path) -> int:
        """Get the number of URLs scanned from internal_all.csv"""
        internal_file = scan_dir / "internal_all.csv"
        
        if not internal_file.exists():
            return 0
        
        try:
            df = pd.read_csv(internal_file, encoding='utf-8')
            return len(df)
        except Exception:
            return 0
    
    def _group_changes_by_type(self, changes: List[ChangeDetected]) -> Dict[str, int]:
        """Group changes by type for summary"""
        change_counts = {}
        
        for change in changes:
            change_type = change.change_type
            change_counts[change_type] = change_counts.get(change_type, 0) + 1
        
        return change_counts
    
    def export_changes_to_csv(self, changes: List[ChangeDetected], output_file: Path) -> bool:
        """Export detected changes to CSV file with enhanced status information"""
        try:
            with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['Category', 'Change Type', 'Status', 'URL', 'Page URL', 'Before', 'After', 'Description']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                for change in changes:
                    # Determine category and status from change_type
                    if 'title' in change.change_type:
                        category = 'Page Title'
                    elif 'meta_description' in change.change_type:
                        category = 'Meta Description'
                    else:
                        category = change.change_type.replace('_', ' ').title()
                    
                    # Determine status
                    if 'unchanged' in change.change_type:
                        status = 'Unchanged'
                    elif 'new' in change.change_type:
                        status = 'Added'
                    elif 'removed' in change.change_type:
                        status = 'Removed'
                    else:
                        status = 'Changed'
                    
                    # Generate description
                    if status == 'Unchanged':
                        description = f"No change detected in {category.lower()}"
                    elif status == 'Added':
                        description = f"New page with {category.lower()}"
                    elif status == 'Removed':
                        description = f"Page removed - {category.lower()} no longer available"
                    else:
                        description = f"{category} changed from baseline to validation"
                    
                    writer.writerow({
                        'Category': category,
                        'Change Type': change.change_type,
                        'Status': status,
                        'URL': change.url,
                        'Page URL': change.page_url or change.url,
                        'Before': change.baseline_value,
                        'After': change.current_value,
                        'Description': description
                    })
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error exporting changes to CSV: {e}")
            return False
    
    def export_changes_to_json(self, changes_result: Dict[str, Any], output_file: Path) -> bool:
        """Export detected changes to JSON file"""
        try:
            with open(output_file, 'w', encoding='utf-8') as jsonfile:
                json.dump(changes_result, jsonfile, indent=2, ensure_ascii=False)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error exporting changes to JSON: {e}")
            return False