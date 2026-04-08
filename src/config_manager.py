"""
Configuration Manager for SEO Migration QA Checker
Handles loading, validation, and management of configuration settings
"""

import yaml
import os
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

class ConfigManager:
    """Manages configuration loading and validation"""
    
    def __init__(self, config_path: str = 'config.yaml'):
        self.config_path = Path(config_path)
        self.config = {}
        self.logger = logging.getLogger(__name__)
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file"""
        try:
            if not self.config_path.exists():
                raise FileNotFoundError(f"Configuration file not found: {self.config_path}")
            
            with open(self.config_path, 'r', encoding='utf-8') as file:
                self.config = yaml.safe_load(file)
            
            self.logger.info(f"Configuration loaded from: {self.config_path}")
            
            # Validate configuration
            self._validate_config()
            
            # Set up data directories
            self._setup_directories()
            
            return self.config
            
        except yaml.YAMLError as e:
            self.logger.error(f"Invalid YAML in configuration file: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Error loading configuration: {e}")
            raise
    
    def _validate_config(self):
        """Validate configuration structure and required fields"""
        required_sections = ['crawler', 'sites', 'data', 'seo_elements', 'validation', 'reports']
        
        for section in required_sections:
            if section not in self.config:
                raise ValueError(f"Missing required configuration section: {section}")
        
        # Security validation
        self._validate_security_settings()
        
        # Validate crawler configuration
        crawler_config = self.config['crawler']
        if 'type' not in crawler_config:
            raise ValueError("Crawler type not specified in configuration")
        
        crawler_type = crawler_config['type']
        if crawler_type not in ['custom', 'screaming-frog']:
            raise ValueError(f"Invalid crawler type: {crawler_type}. Must be 'custom' or 'screaming-frog'")

        # Validate data consistency settings for custom crawler
        if crawler_type == 'custom':
            custom_config = crawler_config.get('custom', {})
            if 'max_meta_description_length' in custom_config:
                if custom_config['max_meta_description_length'] < 160:
                    self.logger.warning("Meta description length limit is very low - may cause truncation issues")

            if 'max_title_length' in custom_config:
                if custom_config['max_title_length'] < 60:
                    self.logger.warning("Title length limit is very low - may cause truncation issues")
        
        # Validate crawler-specific settings
        if crawler_type == 'screaming-frog':
            sf_config = crawler_config.get('screaming_frog', {})
            if 'executable_path' not in sf_config:
                raise ValueError("Screaming Frog executable path not specified")
            
            executable_path = Path(sf_config['executable_path'])
            if not executable_path.exists():
                self.logger.warning(f"Screaming Frog executable not found at: {executable_path}")
        
        # Validate custom crawler settings
        if crawler_type == 'custom':
            custom_config = crawler_config.get('custom', {})
            max_concurrent = custom_config.get('max_concurrent', 10)
            if not isinstance(max_concurrent, int) or max_concurrent < 1 or max_concurrent > 50:
                raise ValueError("max_concurrent must be an integer between 1 and 50")
            
            timeout = custom_config.get('timeout', 30)
            if not isinstance(timeout, (int, float)) or timeout < 5 or timeout > 300:
                raise ValueError("timeout must be a number between 5 and 300 seconds")
        
        # Validate sites list
        sites = self.config.get('sites', [])
        if not sites:
            raise ValueError("No sites specified in configuration")
        
        if not isinstance(sites, list):
            raise ValueError("Sites must be specified as a list")
        
        # Validate URLs
        for site in sites:
            if not isinstance(site, str) or not site.startswith(('http://', 'https://')):
                raise ValueError(f"Invalid site URL: {site}")
            
            # Security check: prevent localhost/internal IPs in production
            if self._is_production_environment():
                if any(dangerous in site.lower() for dangerous in ['localhost', '127.0.0.1', '192.168.', '10.', '172.']):
                    self.logger.warning(f"Potentially unsafe URL in production: {site}")
        
        self.logger.info(f"Configuration validated successfully. {len(sites)} sites configured.")
    
    def _validate_security_settings(self):
        """Validate security-related configuration settings"""
        # Check for secure defaults
        crawler_config = self.config.get('crawler', {})
        
        # Validate rate limiting
        custom_config = crawler_config.get('custom', {})
        delay = custom_config.get('delay_between_requests', 1.0)
        if delay < 0.5:
            self.logger.warning("delay_between_requests is very low - consider increasing to be more respectful to target servers")
        
        # Validate SSL settings
        security_config = self.config.get('security', {})
        ssl_config = security_config.get('ssl', {})
        
        if not ssl_config.get('verify_certificates', True):
            self.logger.warning("SSL certificate verification is disabled - this is not recommended for production")
        
        # Check for sensitive data in config
        config_str = str(self.config).lower()
        sensitive_patterns = ['password', 'secret', 'key', 'token', 'credential']
        for pattern in sensitive_patterns:
            if pattern in config_str and len(config_str.split(pattern)[1].split()[0]) > 10:
                self.logger.warning(f"Potential sensitive data found in configuration: {pattern}")
    
    def _is_production_environment(self) -> bool:
        """Check if running in production environment"""
        env_config = self.config.get('environment', {})
        return env_config.get('name', '').lower() == 'production'
    
    def _setup_directories(self):
        """Create necessary directories based on configuration"""
        base_dir = Path(self.config['data']['base_directory'])
        directories = self.config['data']['directories']
        
        # Create base directory
        base_dir.mkdir(exist_ok=True)
        
        # Create subdirectories
        for dir_name, dir_path in directories.items():
            full_path = base_dir / dir_path
            full_path.mkdir(parents=True, exist_ok=True)
            self.logger.debug(f"Created directory: {full_path}")
        
        # Create reports directory
        reports_dir = Path(self.config['reports']['output_directory'])
        reports_dir.mkdir(exist_ok=True)
        
        # Create logs directory
        logs_dir = Path('logs')
        logs_dir.mkdir(exist_ok=True)
        
        self.logger.info("Directory structure created successfully")
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value by key (supports dot notation)"""
        keys = key.split('.')
        value = self.config
        
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default
    
    def get_sites(self, batch_start: int = 0, batch_size: Optional[int] = None) -> List[str]:
        """Get sites list with optional batching"""
        sites = self.config.get('sites', [])
        
        if batch_size is None:
            return sites[batch_start:]
        else:
            end_idx = min(batch_start + batch_size, len(sites))
            return sites[batch_start:end_idx]
    
    def get_crawler_config(self) -> Dict[str, Any]:
        """Get crawler-specific configuration"""
        crawler_type = self.config['crawler']['type']
        return self.config['crawler'].get(crawler_type, {})
    
    def get_data_directory(self, data_type: str) -> Path:
        """Get full path for specific data type directory"""
        base_dir = Path(self.config['data']['base_directory'])
        dir_name = self.config['data']['directories'].get(data_type, data_type)
        return base_dir / dir_name
    
    def get_seo_elements(self, priority: Optional[str] = None) -> List[str]:
        """Get SEO elements to track, optionally filtered by priority"""
        seo_elements = self.config.get('seo_elements', {})
        
        if priority:
            return seo_elements.get(priority, [])
        else:
            # Return all elements
            all_elements = []
            for element_list in seo_elements.values():
                if isinstance(element_list, list):
                    all_elements.extend(element_list)
            return all_elements
    
    def get_validation_thresholds(self, priority: Optional[str] = None) -> Dict[str, Any]:
        """Get validation thresholds, optionally filtered by priority"""
        thresholds = self.config.get('validation', {}).get('thresholds', {})
        
        if priority:
            return thresholds.get(priority, {})
        else:
            return thresholds
    
    def is_screaming_frog_enabled(self) -> bool:
        """Check if Screaming Frog crawler is enabled"""
        return self.config['crawler']['type'] == 'screaming-frog'
    
    def is_custom_crawler_enabled(self) -> bool:
        """Check if custom Python crawler is enabled"""
        return self.config['crawler']['type'] == 'custom'
    
    def get_screaming_frog_executable(self) -> str:
        """Get Screaming Frog executable path"""
        if not self.is_screaming_frog_enabled():
            raise ValueError("Screaming Frog is not enabled in configuration")
        
        return self.config['crawler']['screaming_frog']['executable_path']
    
    def get_export_tabs(self) -> List[str]:
        """Get Screaming Frog export tabs configuration"""
        if not self.is_screaming_frog_enabled():
            return []
        
        return self.config['crawler']['screaming_frog'].get('export_tabs', [])
    
    def get_exclude_patterns(self) -> List[str]:
        """Get patterns to exclude from crawling"""
        crawler_config = self.get_crawler_config()
        return crawler_config.get('exclude_patterns', [])
    
    def get_performance_settings(self) -> Dict[str, Any]:
        """Get performance-related settings"""
        return self.config.get('performance', {})
    
    def get_report_settings(self) -> Dict[str, Any]:
        """Get report generation settings"""
        return self.config.get('reports', {})
    
    def save_config(self, output_path: Optional[str] = None):
        """Save current configuration to file"""
        if output_path is None:
            output_path = self.config_path
        
        with open(output_path, 'w', encoding='utf-8') as file:
            yaml.dump(self.config, file, default_flow_style=False, indent=2)
        
        self.logger.info(f"Configuration saved to: {output_path}")
    
    def update_config(self, key: str, value: Any):
        """Update configuration value by key (supports dot notation)"""
        keys = key.split('.')
        config_ref = self.config
        
        # Navigate to the parent of the target key
        for k in keys[:-1]:
            if k not in config_ref:
                config_ref[k] = {}
            config_ref = config_ref[k]
        
        # Set the value
        config_ref[keys[-1]] = value
        self.logger.debug(f"Updated configuration: {key} = {value}")
    
    def validate_site_url(self, url: str) -> bool:
        """Validate if a URL is properly formatted"""
        return isinstance(url, str) and url.startswith(('http://', 'https://'))
    
    def add_site(self, url: str):
        """Add a new site to the configuration"""
        if not self.validate_site_url(url):
            raise ValueError(f"Invalid site URL: {url}")
        
        if 'sites' not in self.config:
            self.config['sites'] = []
        
        if url not in self.config['sites']:
            self.config['sites'].append(url)
            self.logger.info(f"Added site to configuration: {url}")
        else:
            self.logger.warning(f"Site already exists in configuration: {url}")
    
    def remove_site(self, url: str):
        """Remove a site from the configuration"""
        if 'sites' in self.config and url in self.config['sites']:
            self.config['sites'].remove(url)
            self.logger.info(f"Removed site from configuration: {url}")
        else:
            self.logger.warning(f"Site not found in configuration: {url}")
    
    def get_migration_settings(self) -> Dict[str, Any]:
        """Get migration-specific settings"""
        return self.config.get('migration', {})
    
    def __str__(self) -> str:
        """String representation of configuration"""
        return f"ConfigManager(config_path={self.config_path}, sites={len(self.config.get('sites', []))}, crawler={self.config.get('crawler', {}).get('type', 'unknown')})"