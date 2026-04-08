"""
Custom Python Crawler Implementation
Alternative crawler for SEO migration validation when Screaming Frog is not available
"""

import asyncio
import aiohttp
import logging
import time
import csv
from typing import Dict, List, Any, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse, parse_qs
from pathlib import Path
from dataclasses import dataclass, asdict
from bs4 import BeautifulSoup
import json
import re
from collections import defaultdict
import ssl
import certifi
from .progress_indicator import LoadingContext, ProgressIndicator, Colors

@dataclass
class CrawlResult:
    """Data class for crawl results"""
    url: str
    status_code: int
    response_time: float
    title: str = ""
    meta_description: str = ""
    h1_tags: List[str] = None
    h2_tags: List[str] = None
    canonical_url: str = ""
    meta_robots: str = ""
    og_title: str = ""
    og_description: str = ""
    og_image: str = ""
    twitter_title: str = ""
    twitter_description: str = ""
    twitter_image: str = ""
    schema_markup: List[Dict] = None
    internal_links: List[str] = None
    external_links: List[str] = None
    images: List[Dict] = None
    word_count: int = 0
    content_hash: str = ""
    redirect_url: str = ""
    redirect_type: int = 0
    redirect_chain: List[Dict] = None
    redirect_chain_length: int = 0
    final_destination: str = ""
    error_message: str = ""
    crawl_timestamp: str = ""
    
    # Enhanced SEO fields
    meta_keywords: str = ""
    meta_refresh: str = ""
    meta_viewport: str = ""
    lang_attribute: str = ""
    hreflang_tags: List[Dict] = None
    is_amp: bool = False
    page_size: int = 0
    load_time: float = 0.0
    
    # Advanced link analysis
    link_details: List[Dict] = None
    outbound_links: List[Dict] = None
    
    # Technical analysis
    http_headers: Dict[str, str] = None
    robots_txt_allowed: bool = True
    sitemap_urls: List[str] = None
    cookies: List[Dict] = None
    
    # Content analysis
    h3_tags: List[str] = None
    h4_tags: List[str] = None
    h5_tags: List[str] = None
    h6_tags: List[str] = None
    alt_text_missing: int = 0
    alt_text_present: int = 0
    
    # Performance metrics
    time_to_first_byte: float = 0.0
    dns_lookup_time: float = 0.0
    ssl_handshake_time: float = 0.0
    
    def __post_init__(self):
        if self.h1_tags is None:
            self.h1_tags = []
        if self.h2_tags is None:
            self.h2_tags = []
        if self.schema_markup is None:
            self.schema_markup = []
        if self.internal_links is None:
            self.internal_links = []
        if self.external_links is None:
            self.external_links = []
        if self.images is None:
            self.images = []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return asdict(self)

class CustomCrawler:
    """Custom Python-based web crawler for SEO analysis"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.crawler_config = config.get('crawler', {}).get('custom', {})
        self.logger = logging.getLogger(__name__)
        
        # Crawler settings
        self.max_concurrent = self.crawler_config.get('max_concurrent_requests', 10)
        self.request_delay = self.crawler_config.get('request_delay', 1.0)
        self.timeout = self.crawler_config.get('timeout', 30)
        self.max_retries = self.crawler_config.get('max_retries', 3)
        self.user_agent = self.crawler_config.get('user_agent', 
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
        
        # Data storage
        self.data_dir = Path(config['data']['base_directory']) / config['data']['directories']['crawl_data']
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Session and semaphore for rate limiting
        self.session = None
        self.semaphore = None
        
        # Crawl statistics
        self.stats = {
            'total_urls': 0,
            'successful_crawls': 0,
            'failed_crawls': 0,
            'redirects': 0,
            'start_time': None,
            'end_time': None
        }
    
    def crawl_site(self, site_url: str, mode: str = 'baseline') -> Dict[str, Any]:
        """Synchronous wrapper for async crawl_site method"""
        # Validate input parameters
        if not site_url:
            raise ValueError("Site URL cannot be empty")
        
        if not site_url.startswith(('http://', 'https://')):
            raise ValueError("Site URL must include protocol (http:// or https://)")
        
        return asyncio.run(self._crawl_site_async(site_url, mode))
    
    async def _crawl_site_async(self, site_url: str, crawl_type: str = 'baseline') -> Dict[str, Any]:
        """Crawl a single site and return results"""

        self.logger.info(f"Starting {crawl_type} crawl for {site_url}")
        self.stats['start_time'] = time.time()

        # Create progress indicator for the entire crawl process
        progress = ProgressIndicator()

        try:
            # Initialize session and semaphore
            progress.start(f"[INIT] Initializing crawler for {site_url}")
            await self._initialize_session()

            # Discover URLs to crawl
            progress.update(f"[DISCOVER] Finding URLs for {site_url}")
            urls_to_crawl = await self._discover_urls(site_url)
            self.stats['total_urls'] = len(urls_to_crawl)

            self.logger.info(f"Discovered {len(urls_to_crawl)} URLs to crawl")

            # Crawl all URLs with progress tracking
            progress.update(f"[CRAWL] Processing {len(urls_to_crawl)} URLs", 0)
            progress._total_items = len(urls_to_crawl)
            crawl_results = await self._crawl_urls_with_progress(urls_to_crawl, site_url, progress)

            # Process and save results
            progress.update(f"[PROCESS] Analyzing crawl results")
            processed_results = self._process_crawl_results(crawl_results, site_url, crawl_type)

            # Save to files
            progress.update(f"[SAVE] Saving crawl data")
            output_files = await self._save_crawl_data(processed_results, site_url, crawl_type)

            self.stats['end_time'] = time.time()
            crawl_duration = self.stats['end_time'] - self.stats['start_time']

            progress.stop(True, f"Crawl completed for {site_url} ({crawl_duration:.1f}s)")

            self.logger.info(f"Crawl completed in {crawl_duration:.2f} seconds")
            self.logger.info(f"Success: {self.stats['successful_crawls']}, Failed: {self.stats['failed_crawls']}")

            # Merge processed_results with additional metadata
            result = processed_results.copy()  # Start with processed data structure
            result.update({
                'output_files': output_files,
                'statistics': self.stats.copy(),
                'crawl_duration': crawl_duration
            })
            return result

        except Exception as e:
            progress.stop(False, f"Crawl failed for {site_url}: {str(e)[:50]}...")
            self.logger.error(f"Error crawling {site_url}: {e}")
            return {
                'site_url': site_url,
                'crawl_type': crawl_type,
                'error': str(e),
                'statistics': self.stats.copy()
            }

        finally:
            await self._cleanup_session()
    
    async def _initialize_session(self):
        """Initialize aiohttp session with proper SSL context"""
        
        # Create SSL context
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        
        # Configure connector
        connector = aiohttp.TCPConnector(
            ssl=ssl_context,
            limit=self.max_concurrent * 2,
            limit_per_host=self.max_concurrent,
            ttl_dns_cache=300,
            use_dns_cache=True
        )
        
        # Configure timeout
        timeout = aiohttp.ClientTimeout(total=self.timeout)
        
        # Create session
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={'User-Agent': self.user_agent}
        )
        
        # Create semaphore for rate limiting
        self.semaphore = asyncio.Semaphore(self.max_concurrent)
    
    async def _cleanup_session(self):
        """Clean up aiohttp session"""
        if self.session:
            await self.session.close()
    
    async def _discover_urls(self, site_url: str) -> List[str]:
        """Discover URLs to crawl from sitemap and robots.txt"""

        self.logger.info(f"Starting URL discovery for {site_url}")

        urls = set()
        parsed_url = urlparse(site_url)
        base_domain = f"{parsed_url.scheme}://{parsed_url.netloc}"

        # Add the main URL
        urls.add(site_url)

        # Get configuration limits for consistent behavior
        max_urls = self.crawler_config.get('max_pages_per_site', 1000)
        discovery_threshold = max_urls // 4
        self.logger.info(f"URL discovery limits: max_urls={max_urls}, deep_discovery_threshold={discovery_threshold}")
        
        try:
            # Try to get sitemap URLs
            sitemap_urls = await self._get_sitemap_urls(base_domain)
            urls.update(sitemap_urls)
            self.logger.info(f"Found {len(sitemap_urls)} URLs from sitemap")

            # Store sitemap URLs for validation comparison
            self.discovered_sitemap_urls = sitemap_urls

            # Always try basic crawling to supplement sitemap URLs
            # This ensures we find pages not listed in sitemap
            crawled_urls = await self._basic_url_discovery(site_url)
            before_basic = len(urls)
            urls.update(crawled_urls)
            self.logger.info(f"Basic crawling found {len(crawled_urls)} URLs, total now: {len(urls)}")

            # Always perform deep discovery for comprehensive scanning
            # Use a more conservative threshold to ensure consistent results
            discovery_threshold = self.crawler_config.get('max_pages_per_site', 1000) // 4  # Use 1/4 as threshold

            if len(urls) < discovery_threshold:
                self.logger.info(f"Performing deep discovery (found {len(urls)}, threshold {discovery_threshold})...")
                deeper_urls = await self._deep_url_discovery(site_url)
                before_deep = len(urls)
                urls.update(deeper_urls)
                self.logger.info(f"Deep discovery found {len(deeper_urls)} URLs, total now: {len(urls)}")
            else:
                self.logger.info(f"Sufficient URLs found ({len(urls)}), skipping deep discovery (threshold: {discovery_threshold})")
            
        except Exception as e:
            self.logger.warning(f"Error during URL discovery: {e}")
            # Fallback to just the main URL
            urls = {site_url}
        
        # Limit URLs based on configuration
        max_urls = self.crawler_config.get('max_urls_per_site', 1000)
        url_list = list(urls)[:max_urls]
        
        return url_list
    
    async def _get_sitemap_urls(self, base_domain: str) -> Set[str]:
        """Extract URLs from sitemap.xml with comprehensive discovery"""

        urls = set()
        sitemap_locations = []

        # Step 1: Check robots.txt for sitemap declarations
        try:
            robots_url = f"{base_domain}/robots.txt"
            self.logger.info(f"Checking robots.txt for sitemaps: {robots_url}")
            async with self.session.get(robots_url) as response:
                if response.status == 200:
                    robots_content = await response.text()
                    for line in robots_content.split('\n'):
                        if line.lower().startswith('sitemap:'):
                            sitemap_url = line.split(':', 1)[1].strip()
                            if sitemap_url:
                                sitemap_locations.append(sitemap_url)
                                self.logger.info(f"Found sitemap in robots.txt: {sitemap_url}")
        except Exception as e:
            self.logger.warning(f"Could not fetch robots.txt from {robots_url}: {e}")

        # Step 2: Add common sitemap locations
        common_sitemaps = [
            f"{base_domain}/sitemap.xml",
            f"{base_domain}/sitemap_index.xml",
            f"{base_domain}/wp-sitemap.xml",
            f"{base_domain}/sitemap-index.xml",
            f"{base_domain}/sitemaps.xml",
            f"{base_domain}/sitemap.xml.gz",
            f"{base_domain}/sitemap/sitemap.xml",
            f"{base_domain}/sitemaps/sitemap.xml"
        ]

        # Add common sitemaps if not already found in robots.txt
        for sitemap_url in common_sitemaps:
            if sitemap_url not in sitemap_locations:
                sitemap_locations.append(sitemap_url)

        self.logger.info(f"Checking {len(sitemap_locations)} potential sitemap URLs")

        # Step 3: Try each sitemap location
        successful_sitemaps = 0
        for sitemap_url in sitemap_locations:
            try:
                self.logger.debug(f"Attempting to fetch sitemap: {sitemap_url}")
                async with self.session.get(sitemap_url, timeout=15) as response:
                    if response.status == 200:
                        content = await response.text()

                        # Parse XML sitemap
                        soup = BeautifulSoup(content, 'xml')

                        current_urls = set()

                        # Check for sitemap index
                        sitemap_tags = soup.find_all('sitemap')
                        if sitemap_tags:
                            # This is a sitemap index
                            self.logger.info(f"Found sitemap index with {len(sitemap_tags)} sub-sitemaps: {sitemap_url}")
                            for sitemap_tag in sitemap_tags:
                                loc_tag = sitemap_tag.find('loc')
                                if loc_tag and loc_tag.text:
                                    try:
                                        sub_sitemap_urls = await self._parse_single_sitemap(loc_tag.text.strip())
                                        current_urls.update(sub_sitemap_urls)
                                    except Exception as e:
                                        self.logger.warning(f"Error processing sub-sitemap {loc_tag.text}: {e}")
                        else:
                            # This is a regular sitemap
                            current_urls = await self._parse_single_sitemap(sitemap_url, content)

                        if current_urls:
                            urls.update(current_urls)
                            successful_sitemaps += 1
                            self.logger.info(f"Successfully extracted {len(current_urls)} URLs from: {sitemap_url}")

                    else:
                        self.logger.debug(f"Sitemap returned status {response.status}: {sitemap_url}")

            except Exception as e:
                self.logger.debug(f"Could not fetch sitemap {sitemap_url}: {e}")
                continue

        self.logger.info(f"Sitemap discovery complete: {successful_sitemaps} successful, {len(urls)} total URLs found")
        return urls

    async def _parse_single_sitemap(self, sitemap_url: str, content: str = None) -> Set[str]:
        """Parse a single sitemap file and extract URLs"""
        urls = set()

        try:
            if content is None:
                async with self.session.get(sitemap_url, timeout=10) as response:
                    if response.status != 200:
                        return urls
                    content = await response.text()

            # Parse XML sitemap
            soup = BeautifulSoup(content, 'xml')

            # Extract URL locations
            url_tags = soup.find_all('url')
            for url_tag in url_tags:
                loc_tag = url_tag.find('loc')
                if loc_tag and loc_tag.text:
                    clean_url = loc_tag.text.strip()
                    if clean_url:
                        urls.add(clean_url)

            self.logger.debug(f"Parsed {len(urls)} URLs from sitemap: {sitemap_url}")

        except Exception as e:
            self.logger.warning(f"Error parsing sitemap {sitemap_url}: {e}")

        return urls
    
    async def _basic_url_discovery(self, start_url: str, max_depth: int = 3) -> Set[str]:
        """Basic URL discovery by following internal links"""

        discovered_urls = set()
        to_crawl = [(start_url, 0)]  # (url, depth)
        crawled = set()

        parsed_start = urlparse(start_url)
        base_domain = f"{parsed_start.scheme}://{parsed_start.netloc}"

        # Increased limits for better discovery
        max_discovery = self.crawler_config.get('max_pages_per_site', 1000) // 2  # Use half for basic discovery
        while to_crawl and len(discovered_urls) < max_discovery:
            current_url, depth = to_crawl.pop(0)
            
            if current_url in crawled or depth > max_depth:
                continue
            
            crawled.add(current_url)
            discovered_urls.add(current_url)
            
            try:
                async with self.session.get(current_url) as response:
                    if response.status == 200:
                        content = await response.text()
                        soup = BeautifulSoup(content, 'html.parser')
                        
                        # Find all links
                        links = soup.find_all('a', href=True)
                        for link in links:
                            href = link['href']
                            full_url = urljoin(current_url, href)
                            parsed_url = urlparse(full_url)
                            
                            # Only follow internal links
                            if (parsed_url.netloc == parsed_start.netloc and
                                full_url not in crawled and
                                len(discovered_urls) < max_discovery):
                                to_crawl.append((full_url, depth + 1))
                
            except Exception as e:
                self.logger.debug(f"Error discovering URLs from {current_url}: {e}")
                continue
        
        return discovered_urls

    async def _deep_url_discovery(self, start_url: str) -> Set[str]:
        """Deep URL discovery using multiple strategies for comprehensive page detection"""

        discovered_urls = set()
        parsed_start = urlparse(start_url)
        base_domain = f"{parsed_start.scheme}://{parsed_start.netloc}"

        try:
            # Strategy 1: Check common WordPress/CMS patterns
            common_patterns = [
                '/blog/', '/news/', '/articles/', '/posts/', '/category/', '/tag/',
                '/page/', '/about/', '/contact/', '/services/', '/products/',
                '/portfolio/', '/gallery/', '/team/', '/careers/', '/resources/',
                '/docs/', '/help/', '/support/', '/faq/', '/privacy/', '/terms/',
                '/sitemap/', '/archive/', '/events/', '/testimonials/'
            ]

            for pattern in common_patterns:
                test_urls = [
                    f"{base_domain}{pattern}",
                    f"{base_domain}/index.php{pattern}",
                    f"{base_domain}{pattern}index.html",
                    f"{base_domain}{pattern}index.php"
                ]

                for test_url in test_urls:
                    try:
                        async with self.session.head(test_url, timeout=5) as response:
                            if response.status == 200:
                                discovered_urls.add(test_url)
                                # Also try to crawl this page for more links
                                page_links = await self._extract_links_from_page(test_url, base_domain)
                                discovered_urls.update(page_links)
                    except:
                        continue

            # Strategy 2: Try robots.txt for more sitemap URLs
            try:
                robots_url = f"{base_domain}/robots.txt"
                async with self.session.get(robots_url) as response:
                    if response.status == 200:
                        robots_content = await response.text()
                        for line in robots_content.split('\n'):
                            if 'sitemap:' in line.lower():
                                sitemap_url = line.split(':', 1)[1].strip()
                                if sitemap_url.startswith('http'):
                                    try:
                                        async with self.session.get(sitemap_url) as sitemap_response:
                                            if sitemap_response.status == 200:
                                                sitemap_content = await sitemap_response.text()
                                                sitemap_soup = BeautifulSoup(sitemap_content, 'xml')
                                                for loc in sitemap_soup.find_all('loc'):
                                                    if loc.text:
                                                        discovered_urls.add(loc.text)
                                    except:
                                        pass
            except:
                pass

            # Strategy 3: Check for pagination and numbered pages
            for i in range(2, 11):  # Check pages 2-10
                paginated_urls = [
                    f"{start_url}?page={i}",
                    f"{start_url}/page/{i}/",
                    f"{start_url}?p={i}",
                    f"{base_domain}/page/{i}/"
                ]

                for paginated_url in paginated_urls:
                    try:
                        async with self.session.head(paginated_url, timeout=3) as response:
                            if response.status == 200:
                                discovered_urls.add(paginated_url)
                    except:
                        continue

        except Exception as e:
            self.logger.warning(f"Error in deep URL discovery: {e}")

        return discovered_urls

    async def _extract_links_from_page(self, url: str, base_domain: str) -> Set[str]:
        """Extract internal links from a specific page"""

        links = set()
        try:
            async with self.session.get(url, timeout=10) as response:
                if response.status == 200:
                    content = await response.text()
                    soup = BeautifulSoup(content, 'html.parser')

                    # Find all links
                    for link in soup.find_all('a', href=True):
                        href = link['href']
                        full_url = urljoin(url, href)
                        parsed_url = urlparse(full_url)

                        # Only include internal links
                        if (parsed_url.netloc == urlparse(base_domain).netloc and
                            not any(pattern in full_url.lower() for pattern in
                                   ['.pdf', '.zip', '.exe', '.dmg', '.jpg', '.png', '.gif', '.css', '.js',
                                    'mailto:', 'tel:', '#', 'wp-admin', 'wp-content/uploads'])):
                            links.add(full_url)

        except Exception as e:
            self.logger.debug(f"Error extracting links from {url}: {e}")

        return links

    async def _crawl_urls(self, urls: List[str], site_url: str) -> List[CrawlResult]:
        """Crawl all URLs concurrently with rate limiting"""
        
        tasks = []
        for url in urls:
            task = asyncio.create_task(self._crawl_single_url(url, site_url))
            tasks.append(task)
        
        # Execute with progress logging
        results = []
        completed = 0
        
        for coro in asyncio.as_completed(tasks):
            result = await coro
            results.append(result)
            completed += 1
            
            if completed % 10 == 0 or completed == len(tasks):
                self.logger.info(f"Crawled {completed}/{len(tasks)} URLs")
        
        return results

    async def _crawl_urls_with_progress(self, urls: List[str], site_url: str, progress: ProgressIndicator) -> List[CrawlResult]:
        """Crawl all URLs concurrently with enhanced progress tracking and percentage display"""

        tasks = []
        for url in urls:
            task = asyncio.create_task(self._crawl_single_url(url, site_url))
            tasks.append(task)

        # Execute with enhanced progress logging and percentage tracking
        results = []
        completed = 0
        total_urls = len(tasks)

        for coro in asyncio.as_completed(tasks):
            result = await coro
            results.append(result)
            completed += 1

            # Calculate percentage
            percentage = (completed / total_urls) * 100

            # Get latest URL for display (truncated)
            latest_url = result.url
            if len(latest_url) > 40:
                latest_url = latest_url[:37] + "..."

            # Update progress with percentage and current URL
            progress.update(
                f"[CRAWL] {latest_url}",
                completed
            )

            # Log progress at intervals with percentage
            if completed % 10 == 0 or completed == total_urls:
                status_summary = f"Success: {sum(1 for r in results if r.status_code == 200)}, " \
                               f"Errors: {sum(1 for r in results if r.status_code >= 400)}"
                self.logger.info(f"Crawling progress: {completed}/{total_urls} ({percentage:.1f}%) - {status_summary}")

        return results

    async def _crawl_single_url(self, url: str, site_url: str) -> CrawlResult:
        """Crawl a single URL and extract SEO data"""
        
        async with self.semaphore:  # Rate limiting
            start_time = time.time()
            
            # Add delay between requests
            if self.request_delay > 0:
                await asyncio.sleep(self.request_delay)
            
            for attempt in range(self.max_retries):
                try:
                    async with self.session.get(url, allow_redirects=False) as response:
                        response_time = time.time() - start_time
                        
                        # Handle redirects with chain analysis
                        if response.status in [301, 302, 303, 307, 308]:
                            redirect_url = response.headers.get('Location', '')
                            if redirect_url:
                                redirect_url = urljoin(url, redirect_url)
                            
                            self.stats['redirects'] += 1
                            
                            # Analyze the complete redirect chain
                            chain_analysis = await self._analyze_redirect_chain(url)
                            
                            return CrawlResult(
                                url=url,
                                status_code=response.status,
                                response_time=response_time,
                                redirect_url=redirect_url,
                                redirect_type=response.status,
                                redirect_chain=chain_analysis['chain'],
                                redirect_chain_length=chain_analysis['chain_length'],
                                final_destination=chain_analysis['final_destination'],
                                crawl_timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
                            )
                        
                        # Get content for successful responses
                        if response.status == 200:
                            content = await response.text()
                            result = self._extract_seo_data(url, response.status, response_time, content, response.headers)
                            self.stats['successful_crawls'] += 1
                            return result
                        else:
                            # Handle error responses
                            self.stats['failed_crawls'] += 1
                            return CrawlResult(
                                url=url,
                                status_code=response.status,
                                response_time=response_time,
                                error_message=f"HTTP {response.status}",
                                crawl_timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
                            )
                
                except asyncio.TimeoutError:
                    if attempt == self.max_retries - 1:
                        self.stats['failed_crawls'] += 1
                        return CrawlResult(
                            url=url,
                            status_code=0,
                            response_time=time.time() - start_time,
                            error_message="Timeout",
                            crawl_timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
                        )
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                
                except Exception as e:
                    if attempt == self.max_retries - 1:
                        self.stats['failed_crawls'] += 1
                        return CrawlResult(
                            url=url,
                            status_code=0,
                            response_time=time.time() - start_time,
                            error_message=str(e),
                            crawl_timestamp=time.strftime('%Y-%m-%d %H:%M:%S')
                        )
                    await asyncio.sleep(2 ** attempt)
    
    def _extract_seo_data(self, url: str, status_code: int, response_time: float, content: str, headers: Dict = None) -> CrawlResult:
        """Extract comprehensive SEO data from HTML content"""
        
        soup = BeautifulSoup(content, 'html.parser')
        
        # Basic page data
        title = soup.find('title')
        title_text = title.get_text().strip() if title else ""

        # Apply configured title length limit for consistency
        max_title_length = self.crawler_config.get('max_title_length', 0)
        if max_title_length > 0 and len(title_text) > max_title_length:
            title_text = title_text[:max_title_length]
        
        # Meta description (with configurable length limit to prevent truncation)
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        meta_description = meta_desc.get('content', '').strip() if meta_desc else ""

        # Apply configured length limit only if specified to ensure consistency
        max_meta_length = self.crawler_config.get('max_meta_description_length', 0)
        if max_meta_length > 0 and len(meta_description) > max_meta_length:
            meta_description = meta_description[:max_meta_length]
        
        # Enhanced meta tags
        meta_keywords = self._get_meta_content(soup, 'name', 'keywords')
        meta_refresh = self._get_meta_content(soup, 'http-equiv', 'refresh')
        meta_viewport = self._get_meta_content(soup, 'name', 'viewport')
        
        # Language detection
        html_tag = soup.find('html')
        lang_attribute = html_tag.get('lang', '') if html_tag else ""
        
        # All heading tags
        h1_tags = [h1.get_text().strip() for h1 in soup.find_all('h1')]
        h2_tags = [h2.get_text().strip() for h2 in soup.find_all('h2')]
        h3_tags = [h3.get_text().strip() for h3 in soup.find_all('h3')]
        h4_tags = [h4.get_text().strip() for h4 in soup.find_all('h4')]
        h5_tags = [h5.get_text().strip() for h5 in soup.find_all('h5')]
        h6_tags = [h6.get_text().strip() for h6 in soup.find_all('h6')]
        
        # Canonical URL
        canonical = soup.find('link', attrs={'rel': 'canonical'})
        canonical_url = canonical.get('href', '') if canonical else ""
        
        # Meta robots
        meta_robots = soup.find('meta', attrs={'name': 'robots'})
        robots_content = meta_robots.get('content', '') if meta_robots else ""
        
        # Hreflang tags
        hreflang_tags = self._extract_hreflang_tags(soup)
        
        # AMP detection
        is_amp = self._detect_amp(soup)
        
        # Open Graph tags
        og_title = self._get_meta_content(soup, 'property', 'og:title')
        og_description = self._get_meta_content(soup, 'property', 'og:description')
        og_image = self._get_meta_content(soup, 'property', 'og:image')
        
        # Twitter Card tags
        twitter_title = self._get_meta_content(soup, 'name', 'twitter:title')
        twitter_description = self._get_meta_content(soup, 'name', 'twitter:description')
        twitter_image = self._get_meta_content(soup, 'name', 'twitter:image')
        
        # Schema markup
        schema_markup = self._extract_schema_markup(soup)
        
        # Enhanced links analysis
        internal_links, external_links = self._extract_links(soup, url)
        link_details = self._extract_link_details(soup, url)
        outbound_links = self._extract_outbound_links(soup, url)
        
        # Enhanced images analysis
        images = self._extract_images(soup, url)
        alt_text_missing, alt_text_present = self._count_alt_text(images)
        
        # Word count (approximate)
        text_content = soup.get_text()
        word_count = len(text_content.split())
        
        # Content hash for comparison
        import hashlib
        content_hash = hashlib.md5(text_content.encode()).hexdigest()
        
        # Page size calculation
        page_size = len(content.encode('utf-8'))
        
        # Sitemap discovery
        sitemap_urls = self._discover_sitemaps(soup, url)
        
        return CrawlResult(
            url=url,
            status_code=status_code,
            response_time=response_time,
            title=title_text,
            meta_description=meta_description,
            h1_tags=h1_tags,
            h2_tags=h2_tags,
            h3_tags=h3_tags,
            h4_tags=h4_tags,
            h5_tags=h5_tags,
            h6_tags=h6_tags,
            canonical_url=canonical_url,
            meta_robots=robots_content,
            og_title=og_title,
            og_description=og_description,
            og_image=og_image,
            twitter_title=twitter_title,
            twitter_description=twitter_description,
            twitter_image=twitter_image,
            schema_markup=schema_markup,
            internal_links=internal_links,
            external_links=external_links,
            link_details=link_details,
            outbound_links=outbound_links,
            images=images,
            word_count=word_count,
            content_hash=content_hash,
            crawl_timestamp=time.strftime('%Y-%m-%d %H:%M:%S'),
            
            # Enhanced fields
            meta_keywords=meta_keywords,
            meta_refresh=meta_refresh,
            meta_viewport=meta_viewport,
            lang_attribute=lang_attribute,
            hreflang_tags=hreflang_tags,
            is_amp=is_amp,
            page_size=page_size,
            load_time=response_time,
            alt_text_missing=alt_text_missing,
            alt_text_present=alt_text_present,
            http_headers=dict(headers) if headers else {},
            sitemap_urls=sitemap_urls
        )
    
    def _get_meta_content(self, soup: BeautifulSoup, attr_name: str, attr_value: str) -> str:
        """Get content from meta tag"""
        meta_tag = soup.find('meta', attrs={attr_name: attr_value})
        return meta_tag.get('content', '').strip() if meta_tag else ""
    
    def _extract_schema_markup(self, soup: BeautifulSoup) -> List[Dict]:
        """Extract JSON-LD schema markup"""
        schema_scripts = soup.find_all('script', type='application/ld+json')
        schema_data = []
        
        for script in schema_scripts:
            try:
                json_data = json.loads(script.string)
                schema_data.append(json_data)
            except (json.JSONDecodeError, AttributeError):
                continue
        
        return schema_data
    
    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> Tuple[List[str], List[str]]:
        """Extract internal and external links"""
        
        parsed_base = urlparse(base_url)
        base_domain = parsed_base.netloc
        
        internal_links = []
        external_links = []
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = urljoin(base_url, href)
            parsed_url = urlparse(full_url)
            
            if parsed_url.netloc == base_domain:
                internal_links.append(full_url)
            elif parsed_url.netloc:  # Has a domain (not a fragment or mailto)
                external_links.append(full_url)
        
        return internal_links, external_links
    
    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> List[Dict]:
        """Extract image information"""
        
        images = []
        
        for img in soup.find_all('img'):
            src = img.get('src', '')
            if src:
                full_url = urljoin(base_url, src)
                image_data = {
                    'src': full_url,
                    'alt': img.get('alt', ''),
                    'title': img.get('title', ''),
                    'width': img.get('width', ''),
                    'height': img.get('height', '')
                }
                images.append(image_data)
        
        return images
    
    def _extract_hreflang_tags(self, soup: BeautifulSoup) -> List[Dict]:
        """Extract hreflang alternate language tags"""
        hreflang_tags = []
        
        hreflang_links = soup.find_all('link', attrs={'rel': 'alternate', 'hreflang': True})
        for link in hreflang_links:
            hreflang_tags.append({
                'hreflang': link.get('hreflang', ''),
                'href': link.get('href', ''),
                'media': link.get('media', '')
            })
        
        return hreflang_tags
    
    def _detect_amp(self, soup: BeautifulSoup) -> bool:
        """Detect if page is AMP (Accelerated Mobile Pages)"""
        # Check for AMP indicators
        html_tag = soup.find('html')
        if html_tag and ('amp' in html_tag.get('class', []) or 'amp' in html_tag.attrs):
            return True
        
        # Check for AMP doctype
        if soup.find('html', attrs={'amp': True}) or soup.find('html', attrs={'⚡': True}):
            return True
        
        # Check for AMP script
        amp_script = soup.find('script', attrs={'src': re.compile(r'ampproject\.org')})
        if amp_script:
            return True
        
        return False
    
    def _extract_link_details(self, soup: BeautifulSoup, base_url: str) -> List[Dict]:
        """Extract detailed link information including anchor text and attributes"""
        link_details = []
        
        for link in soup.find_all('a', href=True):
            href = link.get('href', '')
            if href:
                absolute_url = urljoin(base_url, href)
                parsed_base = urlparse(base_url)
                parsed_link = urlparse(absolute_url)
                
                link_details.append({
                    'url': absolute_url,
                    'anchor_text': link.get_text().strip(),
                    'title': link.get('title', ''),
                    'rel': link.get('rel', ''),
                    'target': link.get('target', ''),
                    'is_internal': parsed_base.netloc == parsed_link.netloc,
                    'is_nofollow': 'nofollow' in link.get('rel', []),
                    'is_external': parsed_base.netloc != parsed_link.netloc,
                    'protocol': parsed_link.scheme
                })
        
        return link_details
    
    def _extract_outbound_links(self, soup: BeautifulSoup, base_url: str) -> List[Dict]:
        """Extract outbound/external links with analysis"""
        outbound_links = []
        parsed_base = urlparse(base_url)
        
        for link in soup.find_all('a', href=True):
            href = link.get('href', '')
            if href:
                absolute_url = urljoin(base_url, href)
                parsed_link = urlparse(absolute_url)
                
                # Only external links
                if parsed_base.netloc != parsed_link.netloc and parsed_link.netloc:
                    outbound_links.append({
                        'url': absolute_url,
                        'domain': parsed_link.netloc,
                        'anchor_text': link.get_text().strip(),
                        'is_nofollow': 'nofollow' in link.get('rel', []),
                        'is_sponsored': 'sponsored' in link.get('rel', []),
                        'is_ugc': 'ugc' in link.get('rel', [])
                    })
        
        return outbound_links
    
    def _count_alt_text(self, images: List[Dict]) -> Tuple[int, int]:
        """Count images with and without alt text"""
        alt_text_missing = 0
        alt_text_present = 0
        
        for img in images:
            if img.get('alt_text', '').strip():
                alt_text_present += 1
            else:
                alt_text_missing += 1
        
        return alt_text_missing, alt_text_present
    
    def _discover_sitemaps(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Discover XML sitemaps from robots.txt and common locations"""
        sitemap_urls = []
        parsed_base = urlparse(base_url)
        base_domain = f"{parsed_base.scheme}://{parsed_base.netloc}"
        
        # Common sitemap locations
        common_locations = [
            '/sitemap.xml',
            '/sitemap_index.xml',
            '/sitemaps.xml',
            '/sitemap.xml.gz'
        ]
        
        for location in common_locations:
            sitemap_urls.append(base_domain + location)
        
        # Check for sitemap links in HTML
        sitemap_links = soup.find_all('link', attrs={'rel': 'sitemap'})
        for link in sitemap_links:
            href = link.get('href', '')
            if href:
                sitemap_urls.append(urljoin(base_url, href))
        
        return list(set(sitemap_urls))  # Remove duplicates
    
    async def _check_robots_txt(self, base_url: str, path: str) -> bool:
        """Check if URL is allowed by robots.txt"""
        try:
            parsed_base = urlparse(base_url)
            robots_url = f"{parsed_base.scheme}://{parsed_base.netloc}/robots.txt"
            
            # Simple implementation - in production you'd want to use urllib.robotparser
            async with aiohttp.ClientSession() as session:
                async with session.get(robots_url, timeout=10) as response:
                    if response.status == 200:
                        robots_content = await response.text()
                        # Basic check - this is simplified
                        if f"Disallow: {path}" in robots_content:
                            return False
            return True
        except:
            return True  # If can't check, assume allowed
    
    async def _analyze_redirect_chain(self, url: str, max_redirects: int = 10) -> Dict[str, Any]:
        """Analyze the complete redirect chain for a URL"""
        redirect_chain = []
        current_url = url
        redirect_count = 0
        
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                connector=aiohttp.TCPConnector(ssl=ssl.create_default_context(cafile=certifi.where()))
            ) as session:
                
                while redirect_count < max_redirects:
                    try:
                        async with session.get(current_url, allow_redirects=False) as response:
                            redirect_chain.append({
                                'url': current_url,
                                'status_code': response.status,
                                'headers': dict(response.headers),
                                'redirect_type': self._get_redirect_type(response.status)
                            })
                            
                            # If not a redirect, we've reached the end
                            if response.status not in [301, 302, 303, 307, 308]:
                                break
                            
                            # Get next URL in chain
                            location = response.headers.get('Location', '')
                            if not location:
                                break
                            
                            # Resolve relative URLs
                            next_url = urljoin(current_url, location)
                            
                            # Prevent infinite loops
                            if next_url == current_url or next_url in [item['url'] for item in redirect_chain]:
                                redirect_chain.append({
                                    'url': next_url,
                                    'status_code': 'LOOP',
                                    'error': 'Redirect loop detected'
                                })
                                break
                            
                            current_url = next_url
                            redirect_count += 1
                    
                    except Exception as e:
                        redirect_chain.append({
                            'url': current_url,
                            'status_code': 'ERROR',
                            'error': str(e)
                        })
                        break
        
        except Exception as e:
            redirect_chain.append({
                'url': url,
                'status_code': 'ERROR',
                'error': f"Chain analysis failed: {str(e)}"
            })
        
        return {
            'chain': redirect_chain,
            'chain_length': len(redirect_chain) - 1,  # Don't count final destination
            'final_destination': redirect_chain[-1]['url'] if redirect_chain else url,
            'has_redirects': len(redirect_chain) > 1,
            'has_redirect_loop': any('LOOP' in str(item.get('status_code', '')) for item in redirect_chain),
            'redirect_types': [item.get('redirect_type', '') for item in redirect_chain if item.get('redirect_type')]
        }
    
    def _get_redirect_type(self, status_code: int) -> str:
        """Get human-readable redirect type"""
        redirect_types = {
            301: 'Permanent Redirect',
            302: 'Temporary Redirect',
            303: 'See Other',
            307: 'Temporary Redirect (Preserve Method)',
            308: 'Permanent Redirect (Preserve Method)'
        }
        return redirect_types.get(status_code, f'HTTP {status_code}')
    
    def _process_crawl_results(self, crawl_results: List[CrawlResult], 
                              site_url: str, crawl_type: str) -> Dict[str, Any]:
        """Process and organize crawl results"""
        
        processed_data = {
            'site_url': site_url,
            'crawl_type': crawl_type,
            'crawl_timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
            'total_urls': len(crawl_results),
            'successful_crawls': sum(1 for r in crawl_results if r.status_code == 200),
            'failed_crawls': sum(1 for r in crawl_results if r.status_code != 200),
            'redirects': sum(1 for r in crawl_results if r.redirect_url),
            'results': [result.to_dict() for result in crawl_results],
            'sitemap_urls': list(getattr(self, 'discovered_sitemap_urls', set()))
        }
        
        # Add summary statistics
        status_codes = defaultdict(int)
        response_times = []
        
        for result in crawl_results:
            status_codes[result.status_code] += 1
            if result.response_time > 0:
                response_times.append(result.response_time)
        
        processed_data['status_code_distribution'] = dict(status_codes)
        
        if response_times:
            processed_data['response_time_stats'] = {
                'min': min(response_times),
                'max': max(response_times),
                'avg': sum(response_times) / len(response_times),
                'median': sorted(response_times)[len(response_times) // 2]
            }
        
        # Analyze redirect chains
        redirect_analysis = self._analyze_redirects(crawl_results)
        processed_data['redirect_analysis'] = redirect_analysis
        
        return processed_data
    
    def _analyze_redirects(self, crawl_results: List[CrawlResult]) -> Dict[str, Any]:
        """Analyze redirect patterns and chains"""
        redirect_data = {
            'total_redirects': 0,
            'redirect_chains': [],
            'chain_lengths': [],
            'redirect_loops': [],
            'long_chains': [],  # Chains longer than 3 redirects
            'redirect_types': defaultdict(int),
            'chain_analysis': {
                'max_chain_length': 0,
                'avg_chain_length': 0,
                'pages_with_redirects': 0,
                'pages_with_long_chains': 0,
                'pages_with_loops': 0
            }
        }
        
        for result in crawl_results:
            if result.redirect_chain and len(result.redirect_chain) > 1:
                redirect_data['total_redirects'] += 1
                redirect_data['redirect_chains'].append({
                    'original_url': result.url,
                    'chain': result.redirect_chain,
                    'chain_length': result.redirect_chain_length,
                    'final_destination': result.final_destination
                })
                
                # Track chain lengths
                chain_length = result.redirect_chain_length
                redirect_data['chain_lengths'].append(chain_length)
                
                # Check for long chains (>3 redirects)
                if chain_length > 3:
                    redirect_data['long_chains'].append({
                        'url': result.url,
                        'chain_length': chain_length,
                        'final_destination': result.final_destination
                    })
                
                # Check for redirect loops
                if any('LOOP' in str(item.get('status_code', '')) for item in result.redirect_chain):
                    redirect_data['redirect_loops'].append({
                        'url': result.url,
                        'chain': result.redirect_chain
                    })
                
                # Count redirect types
                for chain_item in result.redirect_chain:
                    status = chain_item.get('status_code')
                    if isinstance(status, int) and status in [301, 302, 303, 307, 308]:
                        redirect_data['redirect_types'][status] += 1
        
        # Calculate summary statistics
        if redirect_data['chain_lengths']:
            redirect_data['chain_analysis'].update({
                'max_chain_length': max(redirect_data['chain_lengths']),
                'avg_chain_length': sum(redirect_data['chain_lengths']) / len(redirect_data['chain_lengths']),
                'pages_with_redirects': len(redirect_data['chain_lengths']),
                'pages_with_long_chains': len(redirect_data['long_chains']),
                'pages_with_loops': len(redirect_data['redirect_loops'])
            })
        
        return redirect_data
    
    async def _save_crawl_data(self, processed_results: Dict[str, Any], 
                              site_url: str, crawl_type: str) -> Dict[str, str]:
        """Save crawl data to files"""
        
        # Sanitize site name for filename
        site_name = self._sanitize_filename(site_url)
        timestamp = time.strftime('%Y%m%d_%H%M%S')
        
        output_files = {}
        
        try:
            # Save JSON data
            json_filename = f"{site_name}_{crawl_type}_crawl_{timestamp}.json"
            json_path = self.data_dir / json_filename
            
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(processed_results, f, indent=2, ensure_ascii=False)
            
            output_files['json'] = str(json_path)
            
            # Save CSV data
            csv_filename = f"{site_name}_{crawl_type}_crawl_{timestamp}.csv"
            csv_path = self.data_dir / csv_filename
            
            if processed_results['results']:
                # Convert to CSV format
                csv_data = []
                for result in processed_results['results']:
                    # Flatten complex fields
                    csv_row = result.copy()
                    csv_row['h1_tags'] = '; '.join(result.get('h1_tags', []))
                    csv_row['h2_tags'] = '; '.join(result.get('h2_tags', []))
                    csv_row['schema_markup'] = json.dumps(result.get('schema_markup', []))
                    csv_row['internal_links'] = '; '.join(result.get('internal_links', []))
                    csv_row['redirect_chain'] = json.dumps(result.get('redirect_chain', []))
                    csv_row['hreflang_tags'] = json.dumps(result.get('hreflang_tags', []))
                    csv_row['external_links'] = '; '.join(result.get('external_links', []))
                    csv_row['images'] = json.dumps(result.get('images', []))
                    csv_data.append(csv_row)
                
                # Write CSV
                if csv_data:
                    fieldnames = csv_data[0].keys()
                    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(csv_data)
                
                output_files['csv'] = str(csv_path)
            
            self.logger.info(f"Crawl data saved: {len(output_files)} files")
            
        except Exception as e:
            self.logger.error(f"Error saving crawl data: {e}")
            output_files['error'] = str(e)
        
        return output_files
    
    def _sanitize_filename(self, url: str) -> str:
        """Sanitize URL for use in filename"""
        import re
        from urllib.parse import urlparse
        
        parsed = urlparse(url)
        domain = parsed.netloc.replace('www.', '')
        sanitized = re.sub(r'[^\w\-_.]', '_', domain)
        return sanitized
    
    def get_crawl_data(self, site_url: str, crawl_type: str) -> Optional[Dict[str, Any]]:
        """Load existing crawl data"""
        
        site_name = self._sanitize_filename(site_url)
        
        # Find the most recent crawl file
        pattern = f"{site_name}_{crawl_type}_crawl_*.json"
        matching_files = list(self.data_dir.glob(pattern))
        
        if not matching_files:
            return None
        
        # Get the most recent file
        latest_file = max(matching_files, key=lambda x: x.stat().st_mtime)
        
        try:
            with open(latest_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Error loading crawl data from {latest_file}: {e}")
            return None
    
    def cleanup_old_crawl_data(self, retention_days: int = 30):
        """Clean up old crawl data files"""
        import time
        
        cutoff_time = time.time() - (retention_days * 24 * 60 * 60)
        
        for crawl_file in self.data_dir.glob('*'):
            if crawl_file.is_file() and crawl_file.stat().st_mtime < cutoff_time:
                try:
                    crawl_file.unlink()
                    self.logger.info(f"Cleaned up old crawl data: {crawl_file}")
                except Exception as e:
                    self.logger.error(f"Error cleaning up {crawl_file}: {e}")
    
    def get_available_crawl_data(self) -> List[Dict[str, Any]]:
        """Get list of available crawl data files"""
        
        crawl_files = []
        
        for crawl_file in self.data_dir.glob('*.json'):
            if crawl_file.is_file():
                file_info = {
                    'filename': crawl_file.name,
                    'path': str(crawl_file),
                    'size': crawl_file.stat().st_size,
                    'created': time.strftime('%Y-%m-%d %H:%M:%S', 
                                          time.localtime(crawl_file.stat().st_ctime)),
                    'modified': time.strftime('%Y-%m-%d %H:%M:%S', 
                                            time.localtime(crawl_file.stat().st_mtime))
                }
                crawl_files.append(file_info)
        
        return sorted(crawl_files, key=lambda x: x['modified'], reverse=True)