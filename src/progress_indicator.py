#!/usr/bin/env python3
"""
Enhanced Progress Indicator and Loading Functions
Provides animated loading indicators and progress bars for CLI operations
"""

import time
import threading
import sys
from typing import Optional, Callable, Any
from dataclasses import dataclass
from datetime import datetime, timedelta

@dataclass
class ProgressConfig:
    """Configuration for progress indicators"""
    show_spinner: bool = True
    show_elapsed_time: bool = True
    show_estimated_completion: bool = True
    update_interval: float = 0.1
    spinner_chars: str = "|/-\\"  # ASCII-compatible spinner
    success_char: str = "[OK]"
    error_char: str = "[FAIL]"
    warning_char: str = "[WARN]"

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

class ProgressIndicator:
    """Enhanced progress indicator with spinner and progress tracking"""

    def __init__(self, config: Optional[ProgressConfig] = None):
        self.config = config or ProgressConfig()
        self._stop_event = threading.Event()
        self._thread = None
        self._start_time = None
        self._current_message = ""
        self._total_items = 0
        self._completed_items = 0
        self._is_running = False

    def start(self, message: str, total_items: Optional[int] = None):
        """Start the progress indicator"""
        self._current_message = message
        self._total_items = total_items or 0
        self._completed_items = 0
        self._start_time = datetime.now()
        self._stop_event.clear()
        self._is_running = True

        if self.config.show_spinner:
            self._thread = threading.Thread(target=self._animate, daemon=True)
            self._thread.start()
        else:
            self._print_static_message()

    def update(self, message: Optional[str] = None, completed_items: Optional[int] = None):
        """Update progress information"""
        if message:
            self._current_message = message
        if completed_items is not None:
            self._completed_items = completed_items

    def step(self, message: Optional[str] = None):
        """Increment completed items by 1"""
        self._completed_items += 1
        if message:
            self._current_message = message

    def stop(self, success: bool = True, final_message: Optional[str] = None):
        """Stop the progress indicator"""
        self._is_running = False
        self._stop_event.set()

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

        # Clear the current line and show final status
        self._clear_line()

        if final_message:
            message = final_message
        else:
            message = self._current_message

        status_char = self.config.success_char if success else self.config.error_char
        color = Colors.OKGREEN if success else Colors.FAIL

        elapsed = self._get_elapsed_time()
        elapsed_str = f" ({elapsed})" if self.config.show_elapsed_time else ""

        print(f"{color}{status_char} {message}{elapsed_str}{Colors.ENDC}")
        sys.stdout.flush()

    def _animate(self):
        """Animate the spinner"""
        spinner_idx = 0

        while not self._stop_event.is_set():
            if self._is_running:
                spinner_char = self.config.spinner_chars[spinner_idx % len(self.config.spinner_chars)]
                progress_text = self._build_progress_text(spinner_char)

                # Clear line and print new progress
                self._clear_line()
                print(f"\r{progress_text}", end="", flush=True)

                spinner_idx += 1
                time.sleep(self.config.update_interval)

    def _build_progress_text(self, spinner_char: str) -> str:
        """Build the complete progress text"""
        parts = [f"{Colors.OKCYAN}{spinner_char}{Colors.ENDC}"]

        # Add main message
        parts.append(f"{Colors.OKBLUE}{self._current_message}{Colors.ENDC}")

        # Add progress counter if available
        if self._total_items > 0:
            percentage = (self._completed_items / self._total_items) * 100
            progress_bar = self._create_progress_bar(percentage)
            parts.append(f"[{progress_bar}] {self._completed_items}/{self._total_items} ({percentage:.1f}%)")

        # Add elapsed time
        if self.config.show_elapsed_time:
            elapsed = self._get_elapsed_time()
            parts.append(f"Time: {elapsed}")

        # Add estimated completion time
        if self.config.show_estimated_completion and self._total_items > 0 and self._completed_items > 0:
            eta = self._get_estimated_completion()
            if eta:
                parts.append(f"ETA: {eta}")

        return " ".join(parts)

    def _create_progress_bar(self, percentage: float, width: int = 30) -> str:
        """Create a visual progress bar with enhanced display"""
        filled = int(width * percentage / 100)

        # Create ASCII-compatible progress bar
        if filled > 0:
            # Use ASCII characters for compatibility
            full_blocks = "=" * (filled - 1) if filled > 1 else ""
            partial_block = ">" if filled > 0 else ""
            empty_blocks = "." * (width - filled)
            bar = full_blocks + partial_block + empty_blocks
        else:
            bar = "." * width

        # Color coding based on progress
        if percentage >= 90:
            color = Colors.OKGREEN  # Green for near completion
        elif percentage >= 60:
            color = Colors.OKCYAN   # Cyan for good progress
        elif percentage >= 30:
            color = Colors.WARNING  # Yellow for moderate progress
        else:
            color = Colors.OKBLUE   # Blue for early progress

        return f"{color}[{bar}] {percentage:5.1f}%{Colors.ENDC}"

    def _get_elapsed_time(self) -> str:
        """Get elapsed time as a formatted string"""
        if not self._start_time:
            return "0s"

        elapsed = datetime.now() - self._start_time

        if elapsed.total_seconds() < 60:
            return f"{elapsed.total_seconds():.1f}s"
        elif elapsed.total_seconds() < 3600:
            minutes = int(elapsed.total_seconds() // 60)
            seconds = int(elapsed.total_seconds() % 60)
            return f"{minutes}m {seconds}s"
        else:
            hours = int(elapsed.total_seconds() // 3600)
            minutes = int((elapsed.total_seconds() % 3600) // 60)
            return f"{hours}h {minutes}m"

    def _get_estimated_completion(self) -> Optional[str]:
        """Calculate estimated time to completion"""
        if not self._start_time or self._completed_items == 0 or self._total_items == 0:
            return None

        elapsed = datetime.now() - self._start_time
        avg_time_per_item = elapsed.total_seconds() / self._completed_items
        remaining_items = self._total_items - self._completed_items

        if remaining_items <= 0:
            return "Complete"

        eta_seconds = avg_time_per_item * remaining_items
        eta_delta = timedelta(seconds=eta_seconds)

        if eta_seconds < 60:
            return f"{eta_seconds:.0f}s"
        elif eta_seconds < 3600:
            minutes = int(eta_seconds // 60)
            seconds = int(eta_seconds % 60)
            return f"{minutes}m {seconds}s"
        else:
            hours = int(eta_seconds // 3600)
            minutes = int((eta_seconds % 3600) // 60)
            return f"{hours}h {minutes}m"

    def _clear_line(self):
        """Clear the current terminal line"""
        print(f"\r{' ' * 120}\r", end="", flush=True)

    def _print_static_message(self):
        """Print a static message when spinner is disabled"""
        print(f"{Colors.OKBLUE}[WORKING] {self._current_message}...{Colors.ENDC}")

class LoadingContext:
    """Context manager for easy loading indicator usage"""

    def __init__(self, message: str, total_items: Optional[int] = None,
                 config: Optional[ProgressConfig] = None):
        self.message = message
        self.total_items = total_items
        self.progress = ProgressIndicator(config)
        self._success = True
        self._final_message = None

    def __enter__(self):
        self.progress.start(self.message, self.total_items)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        success = exc_type is None and self._success
        self.progress.stop(success, self._final_message)
        return False

    def update(self, message: Optional[str] = None, completed_items: Optional[int] = None):
        """Update progress"""
        self.progress.update(message, completed_items)

    def step(self, message: Optional[str] = None):
        """Step progress forward"""
        self.progress.step(message)

    def set_final_message(self, message: str, success: bool = True):
        """Set final completion message"""
        self._final_message = message
        self._success = success

def loading_decorator(message: str, total_items: Optional[int] = None,
                     config: Optional[ProgressConfig] = None):
    """Decorator to add loading indicator to functions"""
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs) -> Any:
            with LoadingContext(message, total_items, config) as loading:
                try:
                    result = func(*args, **kwargs)
                    loading.set_final_message(f"{message} completed successfully")
                    return result
                except Exception as e:
                    loading.set_final_message(f"{message} failed: {str(e)}", success=False)
                    raise
        return wrapper
    return decorator

class BatchProgressTracker:
    """Track progress for batch operations"""

    def __init__(self, total_items: int, operation_name: str = "Processing"):
        self.total_items = total_items
        self.operation_name = operation_name
        self.completed_items = 0
        self.failed_items = 0
        self.start_time = datetime.now()

    def start_item(self, item_name: str) -> LoadingContext:
        """Start processing an item"""
        progress_msg = f"{self.operation_name} {item_name} ({self.completed_items + 1}/{self.total_items})"
        return LoadingContext(progress_msg)

    def complete_item(self, success: bool = True):
        """Mark an item as completed"""
        if success:
            self.completed_items += 1
        else:
            self.failed_items += 1

    def get_summary(self) -> str:
        """Get completion summary"""
        elapsed = datetime.now() - self.start_time
        elapsed_str = f"{elapsed.total_seconds():.1f}s"

        total_processed = self.completed_items + self.failed_items

        return (f"Batch completed in {elapsed_str}: "
                f"{self.completed_items} successful, {self.failed_items} failed "
                f"({total_processed}/{self.total_items} total)")

# Convenience functions for quick use
def show_loading(message: str, duration: float = 2.0):
    """Show a loading indicator for a specific duration"""
    with LoadingContext(message):
        time.sleep(duration)

def show_progress_for_items(items: list, process_func: Callable, operation_name: str = "Processing"):
    """Show progress while processing a list of items"""
    tracker = BatchProgressTracker(len(items), operation_name)

    for item in items:
        with tracker.start_item(str(item)) as loading:
            try:
                result = process_func(item)
                tracker.complete_item(True)
                loading.set_final_message(f"Completed {item}")
            except Exception as e:
                tracker.complete_item(False)
                loading.set_final_message(f"Failed {item}: {e}", success=False)
                raise

    print(f"\n{Colors.OKGREEN}{tracker.get_summary()}{Colors.ENDC}")

# Example usage and testing functions
def demo_loading_indicators():
    """Demonstrate various loading indicators"""
    print(f"{Colors.HEADER}Loading Indicator Demo{Colors.ENDC}")
    print("=" * 40)

    # Basic spinner
    print("\n1. Basic Spinner:")
    with LoadingContext("Scanning website"):
        time.sleep(3)

    # Progress with items
    print("\n2. Progress with Item Count:")
    with LoadingContext("Processing pages", total_items=5) as loading:
        for i in range(5):
            time.sleep(1)
            loading.step(f"Processing page {i+1}")

    # Batch processing
    print("\n3. Batch Processing:")
    items = ["page1.html", "page2.html", "page3.html"]

    def process_page(page):
        time.sleep(1)  # Simulate processing
        return f"processed {page}"

    show_progress_for_items(items, process_page, "Crawling")

    print(f"\n{Colors.OKGREEN}Demo completed!{Colors.ENDC}")

if __name__ == "__main__":
    demo_loading_indicators()