"""
Comprehensive Error Handling and Logging System
Provides centralized error handling, logging, and recovery mechanisms
"""

import logging
import logging.handlers
import traceback
import sys
import os
import json
import time
from typing import Dict, Any, Optional, List, Callable
from pathlib import Path
from datetime import datetime
from functools import wraps
from dataclasses import dataclass
from enum import Enum

class ErrorSeverity(Enum):
    """Error severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ErrorCategory(Enum):
    """Error categories"""
    CONFIGURATION = "configuration"
    NETWORK = "network"
    CRAWLER = "crawler"
    VALIDATION = "validation"
    REPORT = "report"
    FILE_IO = "file_io"
    SYSTEM = "system"
    USER_INPUT = "user_input"

@dataclass
class ErrorInfo:
    """Structured error information"""
    error_id: str
    timestamp: str
    severity: ErrorSeverity
    category: ErrorCategory
    message: str
    details: str
    traceback: str
    context: Dict[str, Any]
    recovery_suggestion: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'error_id': self.error_id,
            'timestamp': self.timestamp,
            'severity': self.severity.value,
            'category': self.category.value,
            'message': self.message,
            'details': self.details,
            'traceback': self.traceback,
            'context': self.context,
            'recovery_suggestion': self.recovery_suggestion
        }

class ErrorHandler:
    """Centralized error handling and logging system"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logging_config = config.get('logging', {})
        
        # Setup logging directories
        self.log_dir = Path(config['data']['base_directory']) / config['data']['directories']['logs']
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Error tracking
        self.error_count = 0
        self.errors_by_category = {}
        self.recent_errors = []
        self.max_recent_errors = 100
        
        # Setup logging
        self._setup_logging()
        
        # Recovery strategies
        self.recovery_strategies = self._setup_recovery_strategies()
        
        self.logger = logging.getLogger(__name__)
        self.logger.info("Error handling system initialized")
    
    def _setup_logging(self):
        """Setup comprehensive logging configuration"""
        
        # Get logging configuration
        log_level = self.logging_config.get('level', 'INFO').upper()
        max_file_size = self.logging_config.get('max_file_size', 10 * 1024 * 1024)  # 10MB
        backup_count = self.logging_config.get('backup_count', 5)
        
        # Create formatters
        detailed_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
        )
        
        simple_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s'
        )
        
        # Setup root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, log_level))
        
        # Clear existing handlers
        root_logger.handlers.clear()
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, log_level))
        console_handler.setFormatter(simple_formatter)
        root_logger.addHandler(console_handler)
        
        # Main log file handler (rotating)
        main_log_file = self.log_dir / 'seo_qa_checker.log'
        file_handler = logging.handlers.RotatingFileHandler(
            main_log_file,
            maxBytes=max_file_size,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(detailed_formatter)
        root_logger.addHandler(file_handler)
        
        # Error-specific log file
        error_log_file = self.log_dir / 'errors.log'
        error_handler = logging.handlers.RotatingFileHandler(
            error_log_file,
            maxBytes=max_file_size,
            backupCount=backup_count,
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(detailed_formatter)
        root_logger.addHandler(error_handler)
        
        # JSON log file for structured logging
        json_log_file = self.log_dir / 'structured.log'
        json_handler = logging.handlers.RotatingFileHandler(
            json_log_file,
            maxBytes=max_file_size,
            backupCount=backup_count,
            encoding='utf-8'
        )
        json_handler.setLevel(logging.INFO)
        json_handler.setFormatter(logging.Formatter('%(message)s'))
        
        # Create JSON logger
        json_logger = logging.getLogger('json_logger')
        json_logger.addHandler(json_handler)
        json_logger.setLevel(logging.INFO)
        json_logger.propagate = False
    
    def _setup_recovery_strategies(self) -> Dict[ErrorCategory, Callable]:
        """Setup recovery strategies for different error categories"""
        
        return {
            ErrorCategory.NETWORK: self._recover_network_error,
            ErrorCategory.CRAWLER: self._recover_crawler_error,
            ErrorCategory.VALIDATION: self._recover_validation_error,
            ErrorCategory.REPORT: self._recover_report_error,
            ErrorCategory.FILE_IO: self._recover_file_io_error,
            ErrorCategory.CONFIGURATION: self._recover_configuration_error
        }
    
    def handle_error(self, 
                    exception: Exception,
                    severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                    category: ErrorCategory = ErrorCategory.SYSTEM,
                    context: Dict[str, Any] = None,
                    recovery_suggestion: str = None) -> ErrorInfo:
        """Handle an error with comprehensive logging and recovery"""
        
        if context is None:
            context = {}
        
        # Generate error ID
        error_id = f"ERR_{int(time.time())}_{self.error_count}"
        self.error_count += 1
        
        # Get traceback
        tb_str = traceback.format_exc()
        
        # Create error info
        error_info = ErrorInfo(
            error_id=error_id,
            timestamp=datetime.now().isoformat(),
            severity=severity,
            category=category,
            message=str(exception),
            details=f"{type(exception).__name__}: {str(exception)}",
            traceback=tb_str,
            context=context,
            recovery_suggestion=recovery_suggestion or self._get_recovery_suggestion(category, exception)
        )
        
        # Track error statistics
        self._track_error(error_info)
        
        # Log the error
        self._log_error(error_info)
        
        # Attempt recovery if strategy exists
        if category in self.recovery_strategies:
            try:
                recovery_result = self.recovery_strategies[category](exception, context)
                if recovery_result:
                    self.logger.info(f"Recovery successful for error {error_id}")
                    error_info.recovery_suggestion += f" (Recovery attempted: {recovery_result})"
            except Exception as recovery_error:
                self.logger.error(f"Recovery failed for error {error_id}: {recovery_error}")
        
        return error_info
    
    def _track_error(self, error_info: ErrorInfo):
        """Track error statistics"""
        
        # Update category counts
        category = error_info.category.value
        if category not in self.errors_by_category:
            self.errors_by_category[category] = 0
        self.errors_by_category[category] += 1
        
        # Add to recent errors
        self.recent_errors.append(error_info)
        if len(self.recent_errors) > self.max_recent_errors:
            self.recent_errors.pop(0)
    
    def _log_error(self, error_info: ErrorInfo):
        """Log error with appropriate level and format"""
        
        # Standard logging
        log_level = {
            ErrorSeverity.LOW: logging.WARNING,
            ErrorSeverity.MEDIUM: logging.ERROR,
            ErrorSeverity.HIGH: logging.ERROR,
            ErrorSeverity.CRITICAL: logging.CRITICAL
        }[error_info.severity]
        
        logger = logging.getLogger(__name__)
        logger.log(log_level, f"[{error_info.error_id}] {error_info.message}")
        
        if error_info.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]:
            logger.log(log_level, f"Traceback: {error_info.traceback}")
        
        # Structured JSON logging
        json_logger = logging.getLogger('json_logger')
        json_logger.info(json.dumps(error_info.to_dict()))
    
    def _get_recovery_suggestion(self, category: ErrorCategory, exception: Exception) -> str:
        """Get recovery suggestion based on error category and type"""
        
        suggestions = {
            ErrorCategory.NETWORK: {
                'default': "Check network connectivity and retry the operation",
                'TimeoutError': "Increase timeout settings or check network stability",
                'ConnectionError': "Verify the target URL is accessible and retry",
                'SSLError': "Check SSL certificate validity or disable SSL verification for testing"
            },
            ErrorCategory.CRAWLER: {
                'default': "Review crawler configuration and target URL",
                'PermissionError': "Check file permissions and directory access",
                'MemoryError': "Reduce concurrent requests or increase available memory"
            },
            ErrorCategory.VALIDATION: {
                'default': "Check validation rules and input data format",
                'KeyError': "Verify required data fields are present in crawl results",
                'ValueError': "Check data types and value ranges in validation rules"
            },
            ErrorCategory.REPORT: {
                'default': "Check report template and output directory permissions",
                'FileNotFoundError': "Ensure output directory exists and is writable",
                'PermissionError': "Check write permissions for report output directory"
            },
            ErrorCategory.FILE_IO: {
                'default': "Check file paths and permissions",
                'FileNotFoundError': "Verify file exists and path is correct",
                'PermissionError': "Check read/write permissions for the file or directory"
            },
            ErrorCategory.CONFIGURATION: {
                'default': "Review configuration file syntax and required fields",
                'FileNotFoundError': "Ensure configuration file exists at specified path",
                'yaml.YAMLError': "Check YAML syntax in configuration file"
            }
        }
        
        category_suggestions = suggestions.get(category, {'default': "Review error details and try again"})
        exception_type = type(exception).__name__
        
        return category_suggestions.get(exception_type, category_suggestions['default'])
    
    def _recover_network_error(self, exception: Exception, context: Dict[str, Any]) -> Optional[str]:
        """Attempt recovery from network errors"""
        
        if 'retry_count' not in context:
            context['retry_count'] = 0
        
        max_retries = 3
        if context['retry_count'] < max_retries:
            context['retry_count'] += 1
            time.sleep(2 ** context['retry_count'])  # Exponential backoff
            return f"Retrying operation (attempt {context['retry_count']}/{max_retries})"
        
        return None
    
    def _recover_crawler_error(self, exception: Exception, context: Dict[str, Any]) -> Optional[str]:
        """Attempt recovery from crawler errors"""
        
        if isinstance(exception, MemoryError):
            # Suggest reducing concurrent requests
            return "Consider reducing max_concurrent_requests in configuration"
        
        if isinstance(exception, PermissionError):
            # Try to create directories
            try:
                if 'directory' in context:
                    Path(context['directory']).mkdir(parents=True, exist_ok=True)
                    return "Created missing directory"
            except Exception:
                pass
        
        return None
    
    def _recover_validation_error(self, exception: Exception, context: Dict[str, Any]) -> Optional[str]:
        """Attempt recovery from validation errors"""
        
        if isinstance(exception, KeyError):
            # Log missing key for debugging
            missing_key = str(exception).strip("'\"")
            return f"Missing key '{missing_key}' - using default value or skipping validation"
        
        return None
    
    def _recover_report_error(self, exception: Exception, context: Dict[str, Any]) -> Optional[str]:
        """Attempt recovery from report generation errors"""
        
        if isinstance(exception, PermissionError):
            # Try alternative output location
            try:
                if 'output_path' in context:
                    alt_path = Path(context['output_path']).parent / 'temp_reports'
                    alt_path.mkdir(parents=True, exist_ok=True)
                    return f"Using alternative output directory: {alt_path}"
            except Exception:
                pass
        
        return None
    
    def _recover_file_io_error(self, exception: Exception, context: Dict[str, Any]) -> Optional[str]:
        """Attempt recovery from file I/O errors"""
        
        if isinstance(exception, FileNotFoundError):
            # Try to create parent directories
            try:
                if 'file_path' in context:
                    Path(context['file_path']).parent.mkdir(parents=True, exist_ok=True)
                    return "Created missing parent directories"
            except Exception:
                pass
        
        return None
    
    def _recover_configuration_error(self, exception: Exception, context: Dict[str, Any]) -> Optional[str]:
        """Attempt recovery from configuration errors"""
        
        if isinstance(exception, FileNotFoundError):
            # Try to create default configuration
            try:
                if 'config_path' in context:
                    self._create_default_config(context['config_path'])
                    return "Created default configuration file"
            except Exception:
                pass
        
        return None
    
    def _create_default_config(self, config_path: str):
        """Create a default configuration file"""
        
        default_config = {
            'crawler': {
                'preferred': 'screaming_frog',
                'screaming_frog': {
                    'executable_path': 'ScreamingFrogSEOSpider.exe',
                    'max_crawl_depth': 3,
                    'timeout': 300
                },
                'custom': {
                    'max_concurrent_requests': 10,
                    'request_delay': 1.0,
                    'timeout': 30
                }
            },
            'validation': {
                'seo_elements': ['title', 'meta_description', 'h1_tags'],
                'technical_checks': ['status_codes', 'redirects', 'canonical_urls'],
                'content_checks': ['word_count', 'content_hash']
            },
            'reports': {
                'formats': ['html', 'json'],
                'include_screenshots': False
            },
            'data': {
                'base_directory': './data',
                'directories': {
                    'crawl_data': 'crawl_data',
                    'reports': 'reports',
                    'logs': 'logs'
                }
            },
            'logging': {
                'level': 'INFO',
                'max_file_size': 10485760,
                'backup_count': 5
            }
        }
        
        import yaml
        with open(config_path, 'w') as f:
            yaml.dump(default_config, f, default_flow_style=False)
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """Get error statistics and summary"""
        
        return {
            'total_errors': self.error_count,
            'errors_by_category': self.errors_by_category.copy(),
            'recent_errors_count': len(self.recent_errors),
            'most_recent_error': self.recent_errors[-1].to_dict() if self.recent_errors else None,
            'error_rate_by_severity': self._calculate_error_rates()
        }
    
    def _calculate_error_rates(self) -> Dict[str, int]:
        """Calculate error rates by severity"""
        
        rates = {severity.value: 0 for severity in ErrorSeverity}
        
        for error in self.recent_errors:
            rates[error.severity.value] += 1
        
        return rates
    
    def export_error_log(self, output_path: str, format: str = 'json') -> str:
        """Export error log to file"""
        
        try:
            if format.lower() == 'json':
                error_data = {
                    'export_timestamp': datetime.now().isoformat(),
                    'statistics': self.get_error_statistics(),
                    'recent_errors': [error.to_dict() for error in self.recent_errors]
                }
                
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(error_data, f, indent=2, ensure_ascii=False)
            
            elif format.lower() == 'csv':
                import csv
                
                with open(output_path, 'w', newline='', encoding='utf-8') as f:
                    if self.recent_errors:
                        fieldnames = self.recent_errors[0].to_dict().keys()
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        
                        for error in self.recent_errors:
                            writer.writerow(error.to_dict())
            
            self.logger.info(f"Error log exported to {output_path}")
            return output_path
            
        except Exception as e:
            self.logger.error(f"Failed to export error log: {e}")
            raise
    
    def cleanup_old_logs(self, retention_days: int = 30):
        """Clean up old log files"""
        
        cutoff_time = time.time() - (retention_days * 24 * 60 * 60)
        
        for log_file in self.log_dir.glob('*.log*'):
            if log_file.is_file() and log_file.stat().st_mtime < cutoff_time:
                try:
                    log_file.unlink()
                    self.logger.info(f"Cleaned up old log file: {log_file}")
                except Exception as e:
                    self.logger.error(f"Error cleaning up {log_file}: {e}")

def error_handler_decorator(error_handler: ErrorHandler, 
                          category: ErrorCategory = ErrorCategory.SYSTEM,
                          severity: ErrorSeverity = ErrorSeverity.MEDIUM):
    """Decorator for automatic error handling"""
    
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                context = {
                    'function': func.__name__,
                    'args': str(args)[:200],  # Limit context size
                    'kwargs': str(kwargs)[:200]
                }
                error_handler.handle_error(e, severity, category, context)
                raise  # Re-raise the exception after handling
        
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                context = {
                    'function': func.__name__,
                    'args': str(args)[:200],
                    'kwargs': str(kwargs)[:200]
                }
                error_handler.handle_error(e, severity, category, context)
                raise
        
        # Return appropriate wrapper based on function type
        if hasattr(func, '__code__') and func.__code__.co_flags & 0x80:  # CO_COROUTINE
            return async_wrapper
        else:
            return wrapper
    
    return decorator

def setup_global_error_handler(config: Dict[str, Any]) -> ErrorHandler:
    """Setup global error handler and exception hook"""
    
    error_handler = ErrorHandler(config)
    
    # Setup global exception handler
    def handle_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            # Allow KeyboardInterrupt to pass through
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        
        error_handler.handle_error(
            exc_value,
            ErrorSeverity.CRITICAL,
            ErrorCategory.SYSTEM,
            {'exc_type': exc_type.__name__}
        )
        
        # Call the default handler
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
    
    sys.excepthook = handle_exception
    
    return error_handler

class ProgressTracker:
    """Track progress and handle interruptions gracefully"""
    
    def __init__(self, error_handler: ErrorHandler):
        self.error_handler = error_handler
        self.logger = logging.getLogger(__name__)
        self.progress_data = {}
        self.checkpoints = []
    
    def start_operation(self, operation_id: str, total_items: int, description: str = ""):
        """Start tracking an operation"""
        
        self.progress_data[operation_id] = {
            'total_items': total_items,
            'completed_items': 0,
            'start_time': time.time(),
            'description': description,
            'status': 'running',
            'errors': []
        }
        
        self.logger.info(f"Started operation '{operation_id}': {description} ({total_items} items)")
    
    def update_progress(self, operation_id: str, completed_items: int = None, increment: int = 1):
        """Update operation progress"""
        
        if operation_id not in self.progress_data:
            return
        
        if completed_items is not None:
            self.progress_data[operation_id]['completed_items'] = completed_items
        else:
            self.progress_data[operation_id]['completed_items'] += increment
        
        progress = self.progress_data[operation_id]
        percentage = (progress['completed_items'] / progress['total_items']) * 100
        
        if progress['completed_items'] % 10 == 0 or percentage >= 100:
            self.logger.info(f"Operation '{operation_id}': {progress['completed_items']}/{progress['total_items']} ({percentage:.1f}%)")
    
    def complete_operation(self, operation_id: str, success: bool = True):
        """Mark operation as completed"""
        
        if operation_id not in self.progress_data:
            return
        
        self.progress_data[operation_id]['status'] = 'completed' if success else 'failed'
        self.progress_data[operation_id]['end_time'] = time.time()
        
        duration = self.progress_data[operation_id]['end_time'] - self.progress_data[operation_id]['start_time']
        status = "completed successfully" if success else "failed"
        
        self.logger.info(f"Operation '{operation_id}' {status} in {duration:.2f} seconds")
    
    def add_checkpoint(self, operation_id: str, checkpoint_data: Dict[str, Any]):
        """Add a checkpoint for recovery purposes"""
        
        checkpoint = {
            'operation_id': operation_id,
            'timestamp': time.time(),
            'data': checkpoint_data
        }
        
        self.checkpoints.append(checkpoint)
        
        # Keep only recent checkpoints
        if len(self.checkpoints) > 100:
            self.checkpoints = self.checkpoints[-100:]
    
    def get_progress_summary(self) -> Dict[str, Any]:
        """Get summary of all operations"""
        
        return {
            'active_operations': {k: v for k, v in self.progress_data.items() if v['status'] == 'running'},
            'completed_operations': {k: v for k, v in self.progress_data.items() if v['status'] in ['completed', 'failed']},
            'total_checkpoints': len(self.checkpoints)
        }