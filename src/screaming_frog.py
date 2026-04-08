"""
Screaming Frog SEO Spider Integration Module
Handles CLI interactions with Screaming Frog SEO Spider for comprehensive SEO data extraction
"""

import subprocess
import pandas as pd
import json
import logging
import time
import os
import sys
import threading
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from urllib.parse import urlparse
import csv
import shutil
import re

class ScreamingFrogCrawler:
    """Integrates with Screaming Frog SEO Spider CLI for SEO data extraction"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.sf_config = config['crawler']['screaming_frog']
        self.executable_path = self.sf_config['executable_path'] or r"C:\Program Files (x86)\Screaming Frog SEO Spider\ScreamingFrogSEOSpider.exe"
        self.logger = logging.getLogger(__name__)
        
        # Validate Screaming Frog installation
        self._validate_installation()
        
        # Setup data directories
        self.data_dir = Path(config['data']['base_directory'])
        self.sf_exports_dir = self.data_dir / config['data']['directories']['screaming_frog_exports']
        self.sf_exports_dir.mkdir(parents=True, exist_ok=True)
    
    def _validate_installation(self):
        """Validate Screaming Frog SEO Spider installation"""
        executable = Path(self.executable_path)
        
        if not executable.exists():
            raise FileNotFoundError(f"Screaming Frog executable not found: {self.executable_path}")
        
        try:
            # Test CLI access
            result = subprocess.run(
                [self.executable_path, '--help'],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode != 0:
                raise RuntimeError(f"Screaming Frog CLI test failed: {result.stderr}")
            
            self.logger.info("Screaming Frog SEO Spider CLI validated successfully")
            
        except subprocess.TimeoutExpired:
            raise RuntimeError("Screaming Frog CLI test timed out")
        except Exception as e:
            raise RuntimeError(f"Failed to validate Screaming Frog installation: {e}")
    
    def _show_progress_bar(self, current: int, total: int, prefix: str = "Progress", bar_length: int = 50):
        """Display a progress bar in the terminal"""
        if total == 0:
            return
        
        percent = float(current) * 100 / total
        arrow = '-' * int(percent/100 * bar_length - 1) + '>'
        spaces = ' ' * (bar_length - len(arrow))
        
        # Clear the line and print progress bar
        sys.stdout.write(f'\r{prefix}: [{arrow}{spaces}] {percent:.1f}% ({current}/{total})')
        sys.stdout.flush()
        
        if current == total:
            print()  # New line when complete
    
    def _monitor_crawl_progress(self, process, url: str, output_dir: Path):
        """Monitor crawl progress by checking output files and process output"""
        pages_crawled = 0
        last_update = time.time()
        
        print(f"\n🕷️  Starting crawl for {url}")
        print("📊 Monitoring progress...")
        
        while process.poll() is None:
            try:
                # Check for CSV files to estimate progress
                csv_files = list(output_dir.glob("*.csv"))
                if csv_files:
                    # Try to count lines in the main CSV file
                    main_csv = output_dir / "internal_all.csv"
                    if main_csv.exists():
                        try:
                            with open(main_csv, 'r', encoding='utf-8') as f:
                                current_pages = sum(1 for line in f) - 1  # Subtract header
                            
                            if current_pages > pages_crawled:
                                pages_crawled = current_pages
                                elapsed = time.time() - last_update
                                if elapsed >= 2:  # Update every 2 seconds
                                    print(f"📄 Pages crawled: {pages_crawled}")
                                    last_update = time.time()
                        except:
                            pass
                
                # Show a simple spinner if no progress data available
                if time.time() - last_update >= 3:
                    spinner_chars = "|/-\\"
                    spinner_idx = int(time.time()) % len(spinner_chars)
                    print(f"\r🔄 Crawling in progress... {spinner_chars[spinner_idx]}", end="", flush=True)
                
                time.sleep(1)
                
            except Exception as e:
                self.logger.debug(f"Progress monitoring error: {e}")
                break
        
        # Final update
        if pages_crawled > 0:
            print(f"\n✅ Crawl completed! Total pages: {pages_crawled}")
        else:
            print(f"\n✅ Crawl completed!")
    
    def _execute_crawl_with_progress(self, command: str, url: str, output_dir: Path, timeout: int) -> subprocess.CompletedProcess:
        """Execute crawl command with real-time progress monitoring"""
        
        # Start the process
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=True,
            bufsize=1,
            universal_newlines=True
        )
        
        # Start progress monitoring in a separate thread
        progress_thread = threading.Thread(
            target=self._monitor_crawl_progress,
            args=(process, url, output_dir),
            daemon=True
        )
        progress_thread.start()
        
        try:
            # Wait for process to complete with timeout
            stdout, stderr = process.communicate(timeout=timeout)
            
            # Wait for progress thread to finish
            progress_thread.join(timeout=2)
            
            # Create a CompletedProcess-like object for compatibility
            return subprocess.CompletedProcess(
                args=command,
                returncode=process.returncode,
                stdout=stdout,
                stderr=stderr
            )
            
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            print(f"\n⚠️  Crawl timed out after {timeout} seconds")
            raise subprocess.TimeoutExpired(command, timeout, stdout, stderr)
    
    def _get_site_name(self, url: str) -> str:
        """Extract site name from URL for directory naming"""
        parsed = urlparse(url)
        domain = parsed.netloc.replace('www.', '')
        return domain.replace('.', '_').replace(':', '_')
    
    def _build_crawl_command(self, url: str, output_dir: Path) -> List[str]:
        """Build Screaming Frog CLI command for crawling"""
        # Ensure output directory exists before building command
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Build command as string for Windows shell execution
        command_parts = [
            f'"{self.executable_path}"',
            '--headless',
            '--crawl', f'"{url}"',  # Quote the URL to handle special characters
            '--save-crawl',
            '--output-folder', f'"{str(output_dir)}"',
            '--overwrite'
        ]
        
        # Add crawl limits from config (Note: CLI doesn't support max-crawl-depth and max-pages directly)
        # These limits need to be set via configuration file instead
        
        # Note: JavaScript rendering needs to be configured via config file, not CLI
        
        # Add export tabs and bulk exports
        export_tabs = self.sf_config.get('export_tabs', ['Internal:All'])
        if export_tabs:
            command_parts.extend(['--export-tabs', f'"{",".join(export_tabs)}"'])
        
        # Add bulk exports for comprehensive data
        command_parts.extend(['--bulk-export', '"All Inlinks,All Outlinks"'])
        
        # Return as string for shell execution
        return ' '.join(command_parts)
    
    def crawl_site(self, url: str, mode: str = 'baseline') -> Dict[str, Any]:
        """Crawl a single site using Screaming Frog SEO Spider"""
        site_name = self._get_site_name(url)
        timestamp = time.strftime('%Y%m%d_%H%M%S')
        
        # Create output directory
        output_dir = self.sf_exports_dir / mode / f"{site_name}_{timestamp}"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        self.logger.info(f"Starting Screaming Frog crawl for {url} (mode: {mode})")
        
        try:
            # Build and execute crawl command
            command = self._build_crawl_command(url, output_dir)
            
            self.logger.debug(f"Executing command: {command}")
            
            start_time = time.time()
            
            # Execute crawl with interactive progress
            result = self._execute_crawl_with_progress(
                command, 
                url, 
                output_dir, 
                self.sf_config.get('timeout', 300)
            )
            
            crawl_duration = time.time() - start_time
            
            if result.returncode != 0:
                error_msg = f"Screaming Frog crawl failed for {url}"
                if result.stderr.strip():
                    error_msg += f": {result.stderr.strip()}"
                if result.stdout.strip():
                    error_msg += f" | Output: {result.stdout.strip()}"
                
                self.logger.error(error_msg)
                self.logger.debug(f"Return code: {result.returncode}")
                self.logger.debug(f"Command executed: {command}")
                self.logger.debug(f"Full stderr: {result.stderr}")
                self.logger.debug(f"Full stdout: {result.stdout}")
                return {
                    'success': False,
                    'error': error_msg,
                    'url': url,
                    'mode': mode,
                    'duration': crawl_duration,
                    'stderr': result.stderr,
                    'stdout': result.stdout,
                    'return_code': result.returncode
                }
            
            self.logger.info(f"Crawl completed for {url} in {crawl_duration:.2f} seconds")
            
            # Process exported data
            crawl_data = self._process_exported_data(output_dir, url)
            
            # Add metadata
            crawl_data.update({
                'success': True,
                'url': url,
                'mode': mode,
                'crawl_duration': crawl_duration,
                'timestamp': timestamp,
                'output_directory': str(output_dir)
            })
            
            # Save processed data as JSON
            self._save_processed_data(crawl_data, output_dir)
            
            return crawl_data
            
        except subprocess.TimeoutExpired:
            error_msg = f"Screaming Frog crawl timed out for {url}"
            self.logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg,
                'url': url,
                'mode': mode
            }
        except Exception as e:
            error_msg = f"Unexpected error during crawl for {url}: {e}"
            self.logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg,
                'url': url,
                'mode': mode
            }
    
    def _process_exported_data(self, output_dir: Path, url: str) -> Dict[str, Any]:
        """Process CSV exports from Screaming Frog into structured data"""
        processed_data = {
            'site_url': url,
            'pages': [],
            'images': [],
            'external_links': [],
            'redirects': [],
            'response_codes': {},
            'seo_elements': {},
            'statistics': {}
        }
        
        try:
            # Process different CSV exports
            csv_files = {
                'internal': 'internal_all.csv',
                'external': 'external_all.csv',
                'images': 'images_all.csv',
                'page_titles': 'page_titles_all.csv',
                'meta_description': 'meta_description_all.csv',
                'h1': 'h1_all.csv',
                'h2': 'h2_all.csv',
                'schema': 'schema_all.csv',
                'redirects': 'redirects_all.csv',
                'response_codes': 'response_codes_all.csv'
            }
            
            # Process internal pages (main data)
            internal_file = output_dir / csv_files['internal']
            if internal_file.exists():
                processed_data['pages'] = self._process_internal_pages(internal_file)
                processed_data['statistics']['total_pages'] = len(processed_data['pages'])
            
            # Process page titles
            titles_file = output_dir / csv_files['page_titles']
            if titles_file.exists():
                titles_data = self._process_page_titles(titles_file)
                processed_data['seo_elements']['page_titles'] = titles_data
            
            # Process meta descriptions
            meta_file = output_dir / csv_files['meta_description']
            if meta_file.exists():
                meta_data = self._process_meta_descriptions(meta_file)
                processed_data['seo_elements']['meta_descriptions'] = meta_data
            
            # Process H1 tags
            h1_file = output_dir / csv_files['h1']
            if h1_file.exists():
                h1_data = self._process_h1_tags(h1_file)
                processed_data['seo_elements']['h1_tags'] = h1_data
            
            # Process H2 tags
            h2_file = output_dir / csv_files['h2']
            if h2_file.exists():
                h2_data = self._process_h2_tags(h2_file)
                processed_data['seo_elements']['h2_tags'] = h2_data
            
            # Process images
            images_file = output_dir / csv_files['images']
            if images_file.exists():
                processed_data['images'] = self._process_images(images_file)
                processed_data['statistics']['total_images'] = len(processed_data['images'])
            
            # Process external links
            external_file = output_dir / csv_files['external']
            if external_file.exists():
                processed_data['external_links'] = self._process_external_links(external_file)
                processed_data['statistics']['total_external_links'] = len(processed_data['external_links'])
            
            # Process redirects
            redirects_file = output_dir / csv_files['redirects']
            if redirects_file.exists():
                processed_data['redirects'] = self._process_redirects(redirects_file)
                processed_data['statistics']['total_redirects'] = len(processed_data['redirects'])
            
            # Process schema markup
            schema_file = output_dir / csv_files['schema']
            if schema_file.exists():
                schema_data = self._process_schema_markup(schema_file)
                processed_data['seo_elements']['schema_markup'] = schema_data
            
            # Process response codes
            codes_file = output_dir / csv_files['response_codes']
            if codes_file.exists():
                processed_data['response_codes'] = self._process_response_codes(codes_file)
            
            self.logger.info(f"Processed {len(processed_data['pages'])} pages from Screaming Frog export")
            
        except Exception as e:
            self.logger.error(f"Error processing exported data: {e}")
            processed_data['processing_error'] = str(e)
        
        return processed_data
    
    def _process_internal_pages(self, csv_file: Path) -> List[Dict[str, Any]]:
        """Process internal pages CSV export"""
        pages = []
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            
            for _, row in df.iterrows():
                page_data = {
                    'url': row.get('Address', ''),
                    'status_code': row.get('Status Code', 0),
                    'content_type': row.get('Content-Type', ''),
                    'size': row.get('Size (bytes)', 0),
                    'word_count': row.get('Word Count', 0),
                    'title': row.get('Title 1', ''),
                    'title_length': row.get('Title 1 Length', 0),
                    'meta_description': row.get('Meta Description 1', ''),
                    'meta_description_length': row.get('Meta Description 1 Length', 0),
                    'h1': row.get('H1-1', ''),
                    'h1_length': row.get('H1-1 Length', 0),
                    'canonical': row.get('Canonical Link Element 1', ''),
                    'meta_robots': row.get('Meta Robots 1', ''),
                    'indexability': row.get('Indexability', ''),
                    'indexability_status': row.get('Indexability Status', ''),
                    'crawl_depth': row.get('Crawl Depth', 0),
                    'inlinks': row.get('Inlinks', 0),
                    'outlinks': row.get('Outlinks', 0),
                    'external_outlinks': row.get('External Outlinks', 0),
                    'response_time': row.get('Response Time', 0),
                    'last_modified': row.get('Last Modified', ''),
                    'redirect_url': row.get('Redirect URL', ''),
                    'redirect_type': row.get('Redirect Type', '')
                }
                
                pages.append(page_data)
                
        except Exception as e:
            self.logger.error(f"Error processing internal pages CSV: {e}")
        
        return pages
    
    def _process_page_titles(self, csv_file: Path) -> Dict[str, Any]:
        """Process page titles CSV export"""
        titles_data = {
            'titles': [],
            'missing_titles': [],
            'duplicate_titles': [],
            'long_titles': [],
            'short_titles': []
        }
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            title_counts = {}
            
            for _, row in df.iterrows():
                url = row.get('Address', '')
                title = row.get('Title 1', '')
                title_length = row.get('Title 1 Length', 0)
                
                title_data = {
                    'url': url,
                    'title': title,
                    'length': title_length
                }
                
                titles_data['titles'].append(title_data)
                
                # Track for duplicates
                if title:
                    title_counts[title] = title_counts.get(title, 0) + 1
                else:
                    titles_data['missing_titles'].append(url)
                
                # Check length issues
                if title_length > 60:
                    titles_data['long_titles'].append(title_data)
                elif title_length < 30 and title_length > 0:
                    titles_data['short_titles'].append(title_data)
            
            # Find duplicates
            for title, count in title_counts.items():
                if count > 1:
                    duplicate_urls = [t['url'] for t in titles_data['titles'] if t['title'] == title]
                    titles_data['duplicate_titles'].append({
                        'title': title,
                        'count': count,
                        'urls': duplicate_urls
                    })
                    
        except Exception as e:
            self.logger.error(f"Error processing page titles CSV: {e}")
        
        return titles_data
    
    def _process_meta_descriptions(self, csv_file: Path) -> Dict[str, Any]:
        """Process meta descriptions CSV export"""
        meta_data = {
            'descriptions': [],
            'missing_descriptions': [],
            'duplicate_descriptions': [],
            'long_descriptions': [],
            'short_descriptions': []
        }
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            desc_counts = {}
            
            for _, row in df.iterrows():
                url = row.get('Address', '')
                description = row.get('Meta Description 1', '')
                desc_length = row.get('Meta Description 1 Length', 0)
                
                desc_data = {
                    'url': url,
                    'description': description,
                    'length': desc_length
                }
                
                meta_data['descriptions'].append(desc_data)
                
                # Track for duplicates
                if description:
                    desc_counts[description] = desc_counts.get(description, 0) + 1
                else:
                    meta_data['missing_descriptions'].append(url)
                
                # Check length issues
                if desc_length > 160:
                    meta_data['long_descriptions'].append(desc_data)
                elif desc_length < 120 and desc_length > 0:
                    meta_data['short_descriptions'].append(desc_data)
            
            # Find duplicates
            for desc, count in desc_counts.items():
                if count > 1:
                    duplicate_urls = [d['url'] for d in meta_data['descriptions'] if d['description'] == desc]
                    meta_data['duplicate_descriptions'].append({
                        'description': desc,
                        'count': count,
                        'urls': duplicate_urls
                    })
                    
        except Exception as e:
            self.logger.error(f"Error processing meta descriptions CSV: {e}")
        
        return meta_data
    
    def _process_h1_tags(self, csv_file: Path) -> Dict[str, Any]:
        """Process H1 tags CSV export"""
        h1_data = {
            'h1_tags': [],
            'missing_h1': [],
            'multiple_h1': [],
            'duplicate_h1': []
        }
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            h1_counts = {}
            
            for _, row in df.iterrows():
                url = row.get('Address', '')
                h1_text = row.get('H1-1', '')
                h1_count = row.get('H1-1 Count', 0)
                
                h1_entry = {
                    'url': url,
                    'h1_text': h1_text,
                    'h1_count': h1_count
                }
                
                h1_data['h1_tags'].append(h1_entry)
                
                if not h1_text:
                    h1_data['missing_h1'].append(url)
                elif h1_count > 1:
                    h1_data['multiple_h1'].append(h1_entry)
                
                # Track for duplicates
                if h1_text:
                    h1_counts[h1_text] = h1_counts.get(h1_text, 0) + 1
            
            # Find duplicates
            for h1_text, count in h1_counts.items():
                if count > 1:
                    duplicate_urls = [h['url'] for h in h1_data['h1_tags'] if h['h1_text'] == h1_text]
                    h1_data['duplicate_h1'].append({
                        'h1_text': h1_text,
                        'count': count,
                        'urls': duplicate_urls
                    })
                    
        except Exception as e:
            self.logger.error(f"Error processing H1 tags CSV: {e}")
        
        return h1_data
    
    def _process_h2_tags(self, csv_file: Path) -> List[Dict[str, Any]]:
        """Process H2 tags CSV export"""
        h2_data = []
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            
            for _, row in df.iterrows():
                h2_entry = {
                    'url': row.get('Address', ''),
                    'h2_text': row.get('H2-1', ''),
                    'h2_count': row.get('H2-1 Count', 0)
                }
                h2_data.append(h2_entry)
                
        except Exception as e:
            self.logger.error(f"Error processing H2 tags CSV: {e}")
        
        return h2_data
    
    def _process_images(self, csv_file: Path) -> List[Dict[str, Any]]:
        """Process images CSV export"""
        images = []
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            
            for _, row in df.iterrows():
                image_data = {
                    'url': row.get('Address', ''),
                    'source_url': row.get('Source', ''),
                    'alt_text': row.get('Alt Text', ''),
                    'title': row.get('Title', ''),
                    'size': row.get('Size (bytes)', 0),
                    'status_code': row.get('Status Code', 0)
                }
                images.append(image_data)
                
        except Exception as e:
            self.logger.error(f"Error processing images CSV: {e}")
        
        return images
    
    def _process_external_links(self, csv_file: Path) -> List[Dict[str, Any]]:
        """Process external links CSV export"""
        external_links = []
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            
            for _, row in df.iterrows():
                link_data = {
                    'url': row.get('Address', ''),
                    'source_url': row.get('Source', ''),
                    'anchor_text': row.get('Anchor', ''),
                    'status_code': row.get('Status Code', 0),
                    'target': row.get('Target', ''),
                    'rel': row.get('Rel', ''),
                    'follow': row.get('Follow', '')
                }
                external_links.append(link_data)
                
        except Exception as e:
            self.logger.error(f"Error processing external links CSV: {e}")
        
        return external_links
    
    def _process_redirects(self, csv_file: Path) -> List[Dict[str, Any]]:
        """Process redirects CSV export"""
        redirects = []
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            
            for _, row in df.iterrows():
                redirect_data = {
                    'source_url': row.get('Address', ''),
                    'target_url': row.get('Redirect URL', ''),
                    'redirect_type': row.get('Redirect Type', ''),
                    'status_code': row.get('Status Code', 0)
                }
                redirects.append(redirect_data)
                
        except Exception as e:
            self.logger.error(f"Error processing redirects CSV: {e}")
        
        return redirects
    
    def _process_schema_markup(self, csv_file: Path) -> List[Dict[str, Any]]:
        """Process schema markup CSV export"""
        schema_data = []
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            
            for _, row in df.iterrows():
                schema_entry = {
                    'url': row.get('Address', ''),
                    'schema_type': row.get('Schema Type', ''),
                    'schema_markup': row.get('Schema Markup', ''),
                    'validation_errors': row.get('Validation Errors', '')
                }
                schema_data.append(schema_entry)
                
        except Exception as e:
            self.logger.error(f"Error processing schema markup CSV: {e}")
        
        return schema_data
    
    def _process_response_codes(self, csv_file: Path) -> Dict[str, Any]:
        """Process response codes CSV export"""
        response_data = {
            'codes_summary': {},
            'error_pages': [],
            'redirect_pages': []
        }
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8')
            
            for _, row in df.iterrows():
                url = row.get('Address', '')
                status_code = row.get('Status Code', 0)
                
                # Count status codes
                response_data['codes_summary'][status_code] = response_data['codes_summary'].get(status_code, 0) + 1
                
                # Categorize problematic pages
                if status_code >= 400:
                    response_data['error_pages'].append({
                        'url': url,
                        'status_code': status_code
                    })
                elif 300 <= status_code < 400:
                    response_data['redirect_pages'].append({
                        'url': url,
                        'status_code': status_code
                    })
                    
        except Exception as e:
            self.logger.error(f"Error processing response codes CSV: {e}")
        
        return response_data
    
    def _save_processed_data(self, data: Dict[str, Any], output_dir: Path):
        """Save processed data as JSON"""
        json_file = output_dir / 'processed_data.json'
        
        try:
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            self.logger.debug(f"Processed data saved to: {json_file}")
            
            # Also save in the location expected by the validator for baseline/validation data
            if 'mode' in data and data['mode'] in ['baseline', 'validation']:
                self._save_for_validator(data, output_dir)
            
        except Exception as e:
            self.logger.error(f"Error saving processed data: {e}")
    
    def _save_for_validator(self, data: Dict[str, Any], output_dir: Path):
        """Save processed data in the format and location expected by the validator"""
        try:
            # Get the crawl data directory from config
            crawl_data_dir = self.data_dir / self.config['data']['directories']['crawl_data']
            crawl_data_dir.mkdir(parents=True, exist_ok=True)
            
            # Extract site name and timestamp from data
            site_name = self._get_site_name(data['url'])
            timestamp = data.get('timestamp', '')
            mode = data.get('mode', 'baseline')
            
            # Create filename in the format expected by validator: {site_name}_{mode}_crawl_{timestamp}.json
            filename = f"{site_name}_{mode}_crawl_{timestamp}.json"
            validator_file = crawl_data_dir / filename
            
            # Save the data
            with open(validator_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Data saved for validator at: {validator_file}")
            
        except Exception as e:
            self.logger.error(f"Error saving data for validator: {e}")
    
    def get_crawl_data(self, site_url: str, mode: str = 'baseline') -> Optional[Dict[str, Any]]:
        """Retrieve previously crawled data for a site"""
        site_name = self._get_site_name(site_url)
        mode_dir = self.sf_exports_dir / mode
        
        # Find the most recent crawl for this site
        site_dirs = [d for d in mode_dir.glob(f"{site_name}_*") if d.is_dir()]
        
        if not site_dirs:
            return None
        
        # Get the most recent directory (by timestamp)
        latest_dir = max(site_dirs, key=lambda x: x.name.split('_')[-1])
        json_file = latest_dir / 'processed_data.json'
        
        if not json_file.exists():
            return None
        
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Error loading crawl data: {e}")
            return None
    
    def cleanup_old_data(self, retention_days: int = 90):
        """Clean up old crawl data based on retention policy"""
        cutoff_time = time.time() - (retention_days * 24 * 60 * 60)
        
        for mode_dir in self.sf_exports_dir.iterdir():
            if mode_dir.is_dir():
                for site_dir in mode_dir.iterdir():
                    if site_dir.is_dir() and site_dir.stat().st_mtime < cutoff_time:
                        try:
                            shutil.rmtree(site_dir)
                            self.logger.info(f"Cleaned up old data: {site_dir}")
                        except Exception as e:
                            self.logger.error(f"Error cleaning up {site_dir}: {e}")
    
    def get_available_crawls(self, site_url: str) -> List[Dict[str, Any]]:
        """Get list of available crawls for a site"""
        site_name = self._get_site_name(site_url)
        crawls = []
        
        for mode_dir in self.sf_exports_dir.iterdir():
            if mode_dir.is_dir():
                mode = mode_dir.name
                site_dirs = [d for d in mode_dir.glob(f"{site_name}_*") if d.is_dir()]
                
                for site_dir in site_dirs:
                    timestamp = site_dir.name.split('_')[-1]
                    json_file = site_dir / 'processed_data.json'
                    
                    crawl_info = {
                        'mode': mode,
                        'timestamp': timestamp,
                        'directory': str(site_dir),
                        'has_data': json_file.exists()
                    }
                    
                    crawls.append(crawl_info)
        
        return sorted(crawls, key=lambda x: x['timestamp'], reverse=True)