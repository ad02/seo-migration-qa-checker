"""
Report Generation Module
Generates comprehensive HTML and JSON reports for SEO migration validation results
"""

import json
import logging
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime
import base64
from collections import defaultdict
import pandas as pd

class ReportGenerator:
    """Generates comprehensive reports from validation results"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.report_config = config.get('reports', {})
        self.logger = logging.getLogger(__name__)
        
        # Setup report directories
        self.reports_dir = Path(config['data']['base_directory']) / config['data']['directories']['reports']
        self.reports_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_reports(self, validation_results: Dict[str, Any], 
                        report_types: List[str] = None) -> Dict[str, str]:
        """Generate all requested report types"""
        
        if report_types is None:
            # Extract enabled formats from config
            formats_config = self.report_config.get('formats', {})
            report_types = [fmt for fmt, enabled in formats_config.items() if enabled]
            if not report_types:  # Fallback if no formats enabled
                report_types = ['html']
        
        generated_reports = {}
        site_url = validation_results.get('site_url', 'unknown_site')
        timestamp = validation_results.get('validation_timestamp', datetime.now().strftime('%Y%m%d_%H%M%S'))
        
        # Sanitize site name for filename
        site_name = self._sanitize_filename(site_url)
        
        self.logger.info(f"Generating reports for {site_name} with timestamp: {timestamp}")

        try:
            # Generate JSON report
            if 'json' in report_types:
                json_path = self._generate_json_report(validation_results, site_name, timestamp)
                generated_reports['json'] = str(json_path)
                self.logger.info(f"Generated JSON report: {json_path}")

            # Generate HTML report
            if 'html' in report_types:
                html_path = self._generate_html_report(validation_results, site_name, timestamp)
                generated_reports['html'] = str(html_path)
                self.logger.info(f"Generated HTML report: {html_path}")
            
            # Generate CSV summary
            if 'csv' in report_types:
                csv_path = self._generate_csv_report(validation_results, site_name, timestamp)
                generated_reports['csv'] = str(csv_path)
            
            self.logger.info(f"Generated {len(generated_reports)} reports for {site_url}")
            
        except Exception as e:
            self.logger.error(f"Error generating reports: {e}")
            generated_reports['error'] = str(e)
        
        return generated_reports
    
    def _sanitize_filename(self, url: str) -> str:
        """Sanitize URL for use in filename"""
        import re
        from urllib.parse import urlparse
        
        parsed = urlparse(url)
        domain = parsed.netloc.replace('www.', '')
        sanitized = re.sub(r'[^\w\-_.]', '_', domain)
        return sanitized
    
    def _generate_json_report(self, validation_results: Dict[str, Any], 
                             site_name: str, timestamp: str) -> Path:
        """Generate detailed JSON report"""
        
        json_filename = f"{site_name}_validation_report_{timestamp}.json"
        json_path = self.reports_dir / json_filename
        
        # Prepare JSON-serializable data
        json_data = self._prepare_json_data(validation_results)
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"JSON report generated: {json_path}")
        return json_path
    
    def _prepare_json_data(self, validation_results: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare validation results for JSON serialization"""
        
        # Convert ValidationIssue objects to dictionaries if needed
        json_data = validation_results.copy()
        
        if 'issues' in json_data:
            json_data['issues'] = [
                issue.to_dict() if hasattr(issue, 'to_dict') else issue
                for issue in json_data['issues']
            ]
        
        # Add report metadata
        json_data['report_metadata'] = {
            'generated_at': datetime.now().isoformat(),
            'generator_version': '1.0.0',
            'report_type': 'seo_migration_validation'
        }
        
        return json_data
    
    def _generate_html_report(self, validation_results: Dict[str, Any], 
                             site_name: str, timestamp: str) -> Path:
        """Generate comprehensive HTML report"""
        
        html_filename = f"{site_name}_validation_report_{timestamp}.html"
        html_path = self.reports_dir / html_filename
        
        # Generate HTML content
        html_content = self._build_html_report(validation_results)
        
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        self.logger.info(f"HTML report generated: {html_path}")
        return html_path
    
    def _build_html_report(self, validation_results: Dict[str, Any]) -> str:
        """Build comprehensive HTML report"""
        
        site_url = validation_results.get('site_url', 'Unknown Site')
        summary = validation_results.get('summary', {})
        statistics = validation_results.get('statistics', {})
        issues = validation_results.get('issues', [])
        recommendations = validation_results.get('recommendations', [])
        
        # Convert issues to dictionaries if needed
        issues_data = [
            issue.to_dict() if hasattr(issue, 'to_dict') else issue
            for issue in issues
        ]
        
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SEO Migration Validation Report - {site_url}</title>
    <style>
        {self._get_html_styles()}
    </style>
</head>
<body>
    <div class="container">
        {self._build_html_header(validation_results)}
        {self._build_html_summary(summary, statistics)}
        {self._build_html_issues_overview(statistics)}
        {self._build_html_detailed_issues(issues_data)}
        {self._build_html_footer()}
    </div>
    
    <script>
        {self._get_html_scripts()}
    </script>
</body>
</html>
"""
        return html_content
    
    def _get_html_styles(self) -> str:
        """Get CSS styles for HTML report"""
        return """
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            color: #333;
            background-color: #f5f5f5;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }
        
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }

        .header-content {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 20px;
        }

        .header-text h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
        }

        .header-text .subtitle {
            font-size: 1.2em;
            opacity: 0.9;
        }

        .header-actions {
            display: flex;
            align-items: center;
        }

        .csv-button {
            background: rgba(255, 255, 255, 0.2);
            border: 2px solid rgba(255, 255, 255, 0.3);
            color: white;
            padding: 12px 20px;
            border-radius: 8px;
            font-size: 1em;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s ease;
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .csv-button:hover {
            background: rgba(255, 255, 255, 0.3);
            border-color: rgba(255, 255, 255, 0.5);
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(0,0,0,0.2);
        }

        .csv-button:active {
            transform: translateY(0);
        }
        
        .card {
            background: white;
            border-radius: 10px;
            padding: 25px;
            margin-bottom: 25px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        
        .card h2 {
            color: #2c3e50;
            margin-bottom: 20px;
            font-size: 1.8em;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }
        
        .summary-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 20px;
        }
        
        .summary-item {
            text-align: center;
            padding: 20px;
            border-radius: 8px;
            color: white;
        }
        
        .summary-item.critical { background: #e74c3c; }
        .summary-item.high { background: #f39c12; }
        .summary-item.medium { background: #f1c40f; color: #333; }
        .summary-item.low { background: #27ae60; }
        .summary-item.total { background: #3498db; }
        
        .summary-item .number {
            font-size: 2.5em;
            font-weight: bold;
            display: block;
        }
        
        .summary-item .label {
            font-size: 0.9em;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        
        .recommendations {
            background: #ecf0f1;
            border-left: 5px solid #3498db;
            padding: 20px;
            margin: 20px 0;
        }
        
        .recommendations ul {
            list-style: none;
        }
        
        .recommendations li {
            margin: 10px 0;
            padding: 10px;
            background: white;
            border-radius: 5px;
            border-left: 3px solid #3498db;
        }
        
        .chart-container {
            margin: 20px 0;
            text-align: center;
        }
        
        .issues-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }
        
        .issues-table th,
        .issues-table td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }
        
        .issues-table th {
            background-color: #f8f9fa;
        }
        
        .change-cell {
            background-color: #f8f9fa;
            font-family: monospace;
            font-size: 0.9em;
            max-width: 300px;
            word-wrap: break-word;
        }
        
        .change-cell strong {
            color: #2c3e50;
            font-weight: 600;
        }
        
        .issues-table tr:hover {
            background-color: #f8f9fa;
        }
        
        .severity-badge {
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 0.8em;
            font-weight: bold;
            text-transform: uppercase;
        }
        
        .severity-critical { background: #e74c3c; color: white; }
        .severity-high { background: #f39c12; color: white; }
        .severity-medium { background: #f1c40f; color: #333; }
        .severity-low { background: #27ae60; color: white; }
        
        .category-badge {
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 0.8em;
            background: #ecf0f1;
            color: #2c3e50;
        }
        
        .url-cell {
            max-width: 300px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }
        
        .url-cell:hover {
            overflow: visible;
            white-space: normal;
            word-break: break-all;
        }
        
        .filter-controls {
            margin: 20px 0;
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
        }
        
        .filter-controls select,
        .filter-controls input {
            padding: 8px 12px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 14px;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }
        
        .stat-card {
            background: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            border-left: 4px solid #3498db;
        }
        
        .stat-card h3 {
            color: #2c3e50;
            margin-bottom: 10px;
        }
        
        .stat-list {
            list-style: none;
        }
        
        .stat-list li {
            padding: 5px 0;
            border-bottom: 1px solid #ecf0f1;
        }
        
        .stat-list li:last-child {
            border-bottom: none;
        }
        
        .footer {
            text-align: center;
            padding: 20px;
            color: #7f8c8d;
            font-size: 0.9em;
        }
        
        @media (max-width: 768px) {
            .container {
                padding: 10px;
            }
            
            .header h1 {
                font-size: 2em;
            }
            
            .summary-grid {
                grid-template-columns: repeat(2, 1fr);
            }
            
            .filter-controls {
                flex-direction: column;
            }
            
            .issues-table {
                font-size: 0.9em;
            }
        }
        """
    
    def _build_html_header(self, validation_results: Dict[str, Any]) -> str:
        """Build HTML header section"""
        site_url = validation_results.get('site_url', 'Unknown Site')
        validation_timestamp = validation_results.get('validation_timestamp', 'Unknown')
        baseline_timestamp = validation_results.get('baseline_timestamp', 'Unknown')

        # Extract site name for CSV filename
        import re
        from urllib.parse import urlparse
        parsed = urlparse(site_url)
        domain = parsed.netloc.replace('www.', '')
        site_name = re.sub(r'[^\w\-_.]', '_', domain)
        csv_filename = f"{site_name}_validation_summary_{validation_timestamp}.csv"

        return f"""
        <div class="header">
            <div class="header-content">
                <div class="header-text">
                    <h1>🔍 SEO Migration Validation Report</h1>
                    <div class="subtitle">
                        <strong>Site:</strong> {site_url}<br>
                        <strong>Validation Date:</strong> {validation_timestamp}<br>
                        <strong>Baseline Date:</strong> {baseline_timestamp}
                    </div>
                </div>
                <div class="header-actions">
                    <button class="csv-button" onclick="openCSVFile('{csv_filename}')" title="Open CSV Report">
                        📊 Open CSV Report
                    </button>
                </div>
            </div>
        </div>
        """
    
    def _build_html_summary(self, summary: Dict[str, Any], statistics: Dict[str, Any]) -> str:
        """Build HTML summary section"""
        total_issues = summary.get('total_issues', 0)
        critical_issues = summary.get('critical_issues', 0)
        high_issues = summary.get('high_issues', 0)
        medium_issues = summary.get('medium_issues', 0)
        low_issues = summary.get('low_issues', 0)
        
        return f"""
        <div class="card">
            <h2>📊 Validation Summary</h2>
            <div class="summary-grid">
                <div class="summary-item total">
                    <span class="number">{total_issues}</span>
                    <span class="label">Total Issues</span>
                </div>
                <div class="summary-item critical">
                    <span class="number">{critical_issues}</span>
                    <span class="label">Critical</span>
                </div>
                <div class="summary-item high">
                    <span class="number">{high_issues}</span>
                    <span class="label">High Priority</span>
                </div>
                <div class="summary-item medium">
                    <span class="number">{medium_issues}</span>
                    <span class="label">Medium Priority</span>
                </div>
                <div class="summary-item low">
                    <span class="number">{low_issues}</span>
                    <span class="label">Low Priority</span>
                </div>
            </div>
        </div>
        """
    
    def _build_html_recommendations(self, recommendations: List[str]) -> str:
        """Build HTML recommendations section"""
        if not recommendations:
            return ""
        
        recommendations_html = "\n".join([f"<li>{rec}</li>" for rec in recommendations])
        
        return f"""
        <div class="card">
            <h2>💡 Key Recommendations</h2>
            <div class="recommendations">
                <ul>
                    {recommendations_html}
                </ul>
            </div>
        </div>
        """
    
    def _build_html_issues_overview(self, statistics: Dict[str, Any]) -> str:
        """Build HTML issues overview section"""
        issues_by_category = statistics.get('issues_by_category', {})
        most_common_issues = statistics.get('most_common_issues', [])
        affected_urls_count = statistics.get('affected_urls_count', 0)
        
        # Build category stats
        category_stats = ""
        for category, count in issues_by_category.items():
            category_stats += f"<li><strong>{category.title()}:</strong> {count} issues</li>"
        
        # Build common issues stats
        common_issues_stats = ""
        for issue in most_common_issues[:5]:
            common_issues_stats += f"<li><strong>{issue['issue_type'].replace('_', ' ').title()}:</strong> {issue['count']} occurrences</li>"
        
        return f"""
        <div class="card">
            <h2>📈 Detailed Statistics</h2>
            <div class="stats-grid">
                <div class="stat-card">
                    <h3>Issues by Category</h3>
                    <ul class="stat-list">
                        {category_stats}
                    </ul>
                </div>
                <div class="stat-card">
                    <h3>Most Common Issues</h3>
                    <ul class="stat-list">
                        {common_issues_stats}
                    </ul>
                </div>
                <div class="stat-card">
                    <h3>Impact Summary</h3>
                    <ul class="stat-list">
                        <li><strong>Affected URLs:</strong> {affected_urls_count}</li>
                        <li><strong>Total Issues:</strong> {statistics.get('total_issues', 0)}</li>
                    </ul>
                </div>
            </div>
        </div>
        """
    
    def _build_html_detailed_issues(self, issues: List[Dict[str, Any]]) -> str:
        """Build HTML detailed issues section"""
        if not issues:
            return """
            <div class="card">
                <h2>✅ Detailed Issues</h2>
                <p>No issues found! Your migration appears to be successful.</p>
            </div>
            """
        
        # Build filter controls
        filter_controls = """
        <div class="filter-controls">
            <select id="severityFilter">
                <option value="">All Severities</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
            </select>
            <select id="categoryFilter">
                <option value="">All Categories</option>
                <option value="seo">SEO</option>
                <option value="technical">Technical</option>
                <option value="content">Content</option>
                <option value="structure">Structure</option>
            </select>
            <input type="text" id="urlFilter" placeholder="Filter by URL...">
        </div>
        """
        
        # Build issues table
        table_rows = ""
        for issue in issues:
            severity = issue.get('severity', 'unknown')
            category = issue.get('category', 'unknown')
            issue_type = issue.get('issue_type', 'unknown').replace('_', ' ').title()
            url = issue.get('url', '')
            description = issue.get('description', '')
            baseline_value = issue.get('baseline_value', '')
            current_value = issue.get('current_value', '')
            
            # Truncate long URLs for display
            display_url = url if len(url) <= 50 else url[:47] + "..."
            
            # Format baseline and current values for display
            def format_value(value):
                if value is None or value == '':
                    return '<em>N/A</em>'
                elif isinstance(value, str) and len(str(value)) > 100:
                    return str(value)[:97] + "..."
                else:
                    return str(value)
            
            baseline_display = format_value(baseline_value)
            current_display = format_value(current_value)
            
            table_rows += f"""
            <tr data-severity="{severity}" data-category="{category}" data-url="{url.lower()}">
                <td><span class="severity-badge severity-{severity}">{severity}</span></td>
                <td><span class="category-badge">{category}</span></td>
                <td>{issue_type}</td>
                <td class="url-cell" title="{url}">{display_url}</td>
                <td>{description}</td>
                <td class="change-cell"><strong>Before:</strong> {baseline_display}<br><strong>After:</strong> {current_display}</td>
            </tr>
            """
        
        return f"""
        <div class="card">
            <h2>📊 Detected Changes</h2>
            {filter_controls}
            <table class="issues-table" id="issuesTable">
                <thead>
                    <tr>
                        <th>Severity</th>
                        <th>Category</th>
                        <th>Issue Type</th>
                        <th>URL</th>
                        <th>Description</th>
                        <th>Changes (Before → After)</th>
                    </tr>
                </thead>
                <tbody>
                    {table_rows}
                </tbody>
            </table>
        </div>
        """
    
    def _build_html_footer(self) -> str:
        """Build HTML footer section"""
        return f"""
        <div class="footer">
            <p>Report generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} by SEO Migration QA Checker v1.0</p>
        </div>
        """
    
    def _get_html_scripts(self) -> str:
        """Get JavaScript for HTML report interactivity"""
        return """
        // CSV file opening functionality
        function openCSVFile(filename) {
            try {
                // Try to create a link to the CSV file in the same directory
                const csvUrl = filename;

                // Create a temporary link element
                const link = document.createElement('a');
                link.href = csvUrl;
                link.download = filename;

                // Try to open the CSV file
                // First attempt: Try to navigate to the CSV file
                window.open(csvUrl, '_blank');

            } catch (error) {
                // Fallback: Show user the filename and directory
                alert(`Please open the CSV file manually:\\n\\nFilename: ${filename}\\nLocation: Same directory as this HTML report\\n\\nYou can also find it in the data/reports/ folder.`);
            }
        }

        // Filter functionality
        document.addEventListener('DOMContentLoaded', function() {
            const severityFilter = document.getElementById('severityFilter');
            const categoryFilter = document.getElementById('categoryFilter');
            const urlFilter = document.getElementById('urlFilter');
            const table = document.getElementById('issuesTable');
            
            if (!table) return;
            
            const rows = table.querySelectorAll('tbody tr');
            
            function filterTable() {
                const severityValue = severityFilter.value.toLowerCase();
                const categoryValue = categoryFilter.value.toLowerCase();
                const urlValue = urlFilter.value.toLowerCase();
                
                rows.forEach(row => {
                    const severity = row.dataset.severity;
                    const category = row.dataset.category;
                    const url = row.dataset.url;
                    
                    const severityMatch = !severityValue || severity === severityValue;
                    const categoryMatch = !categoryValue || category === categoryValue;
                    const urlMatch = !urlValue || url.includes(urlValue);
                    
                    if (severityMatch && categoryMatch && urlMatch) {
                        row.style.display = '';
                    } else {
                        row.style.display = 'none';
                    }
                });
            }
            
            severityFilter.addEventListener('change', filterTable);
            categoryFilter.addEventListener('change', filterTable);
            urlFilter.addEventListener('input', filterTable);
        });
        """
    
    def _generate_csv_report(self, validation_results: Dict[str, Any], 
                            site_name: str, timestamp: str) -> Path:
        """Generate CSV summary report"""
        
        csv_filename = f"{site_name}_validation_summary_{timestamp}.csv"
        csv_path = self.reports_dir / csv_filename
        
        issues = validation_results.get('issues', [])
        
        # Convert issues to DataFrame
        if issues:
            # Convert ValidationIssue objects to dictionaries if needed
            issues_data = [
                issue.to_dict() if hasattr(issue, 'to_dict') else issue
                for issue in issues
            ]
            
            df = pd.DataFrame(issues_data)
            
            # Reorder columns for better readability - focus on changes only
            column_order = ['severity', 'category', 'issue_type', 'change_type', 'url', 'description',
                          'baseline_value', 'current_value']
            
            # Only include columns that exist in the data
            available_columns = [col for col in column_order if col in df.columns]
            df = df[available_columns]
            
            # Save to CSV
            df.to_csv(csv_path, index=False, encoding='utf-8')
        else:
            # Create empty CSV with headers - focus on changes only
            df = pd.DataFrame(columns=['severity', 'category', 'issue_type', 'change_type', 'url', 'description', 'baseline_value', 'current_value'])
            df.to_csv(csv_path, index=False, encoding='utf-8')
        
        self.logger.info(f"CSV report generated: {csv_path}")
        return csv_path
    
    def generate_batch_summary_report(self, batch_results: List[Dict[str, Any]]) -> Dict[str, str]:
        """Generate summary report for batch validation results"""
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Generate batch summary JSON
        json_filename = f"batch_validation_summary_{timestamp}.json"
        json_path = self.reports_dir / json_filename
        
        # Generate batch summary HTML
        html_filename = f"batch_validation_summary_{timestamp}.html"
        html_path = self.reports_dir / html_filename
        
        try:
            # Prepare batch summary data
            batch_summary = self._prepare_batch_summary(batch_results)
            
            # Generate JSON report
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(batch_summary, f, indent=2, ensure_ascii=False)
            
            # Generate HTML report
            html_content = self._build_batch_html_report(batch_summary)
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            self.logger.info(f"Batch summary reports generated: JSON and HTML")
            
            return {
                'json': str(json_path),
                'html': str(html_path)
            }
            
        except Exception as e:
            self.logger.error(f"Error generating batch summary reports: {e}")
            return {'error': str(e)}
    
    def _prepare_batch_summary(self, batch_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Prepare batch summary data"""
        
        total_sites = len(batch_results)
        successful_validations = sum(1 for result in batch_results if result.get('summary', {}).get('total_issues', 0) >= 0)
        failed_validations = total_sites - successful_validations
        
        # Aggregate statistics
        total_issues = sum(result.get('summary', {}).get('total_issues', 0) for result in batch_results)
        total_critical = sum(result.get('summary', {}).get('critical_issues', 0) for result in batch_results)
        total_high = sum(result.get('summary', {}).get('high_issues', 0) for result in batch_results)
        total_medium = sum(result.get('summary', {}).get('medium_issues', 0) for result in batch_results)
        total_low = sum(result.get('summary', {}).get('low_issues', 0) for result in batch_results)
        
        # Site-by-site summary
        site_summaries = []
        for result in batch_results:
            site_summary = {
                'site_url': result.get('site_url', 'Unknown'),
                'total_issues': result.get('summary', {}).get('total_issues', 0),
                'critical_issues': result.get('summary', {}).get('critical_issues', 0),
                'high_issues': result.get('summary', {}).get('high_issues', 0),
                'validation_status': 'success' if 'error' not in result else 'failed'
            }
            site_summaries.append(site_summary)
        
        # Sort by total issues (descending)
        site_summaries.sort(key=lambda x: x['total_issues'], reverse=True)
        
        return {
            'batch_metadata': {
                'generated_at': datetime.now().isoformat(),
                'total_sites': total_sites,
                'successful_validations': successful_validations,
                'failed_validations': failed_validations
            },
            'aggregate_statistics': {
                'total_issues': total_issues,
                'critical_issues': total_critical,
                'high_issues': total_high,
                'medium_issues': total_medium,
                'low_issues': total_low
            },
            'site_summaries': site_summaries,
            'detailed_results': batch_results
        }
    
    def _build_batch_html_report(self, batch_summary: Dict[str, Any]) -> str:
        """Build HTML report for batch validation results"""
        
        metadata = batch_summary.get('batch_metadata', {})
        stats = batch_summary.get('aggregate_statistics', {})
        site_summaries = batch_summary.get('site_summaries', [])
        
        # Build site summaries table
        site_rows = ""
        for site in site_summaries:
            status_class = "success" if site['validation_status'] == 'success' else "failed"
            site_rows += f"""
            <tr class="{status_class}">
                <td>{site['site_url']}</td>
                <td>{site['total_issues']}</td>
                <td>{site['critical_issues']}</td>
                <td>{site['high_issues']}</td>
                <td><span class="status-badge status-{site['validation_status']}">{site['validation_status']}</span></td>
            </tr>
            """
        
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Batch SEO Migration Validation Report</title>
    <style>
        {self._get_html_styles()}
        .status-badge {{ padding: 4px 8px; border-radius: 4px; font-size: 0.8em; font-weight: bold; }}
        .status-success {{ background: #27ae60; color: white; }}
        .status-failed {{ background: #e74c3c; color: white; }}
        .success {{ background-color: #d4edda; }}
        .failed {{ background-color: #f8d7da; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 Batch SEO Migration Validation Report</h1>
            <div class="subtitle">
                <strong>Total Sites:</strong> {metadata.get('total_sites', 0)}<br>
                <strong>Generated:</strong> {metadata.get('generated_at', 'Unknown')}<br>
                <strong>Success Rate:</strong> {metadata.get('successful_validations', 0)}/{metadata.get('total_sites', 0)}
            </div>
        </div>
        
        <div class="card">
            <h2>📈 Aggregate Statistics</h2>
            <div class="summary-grid">
                <div class="summary-item total">
                    <span class="number">{stats.get('total_issues', 0)}</span>
                    <span class="label">Total Issues</span>
                </div>
                <div class="summary-item critical">
                    <span class="number">{stats.get('critical_issues', 0)}</span>
                    <span class="label">Critical</span>
                </div>
                <div class="summary-item high">
                    <span class="number">{stats.get('high_issues', 0)}</span>
                    <span class="label">High Priority</span>
                </div>
                <div class="summary-item medium">
                    <span class="number">{stats.get('medium_issues', 0)}</span>
                    <span class="label">Medium Priority</span>
                </div>
                <div class="summary-item low">
                    <span class="number">{stats.get('low_issues', 0)}</span>
                    <span class="label">Low Priority</span>
                </div>
            </div>
        </div>
        
        <div class="card">
            <h2>🌐 Site-by-Site Summary</h2>
            <table class="issues-table">
                <thead>
                    <tr>
                        <th>Site URL</th>
                        <th>Total Issues</th>
                        <th>Critical Issues</th>
                        <th>High Issues</th>
                        <th>Status</th>
                    </tr>
                </thead>
                <tbody>
                    {site_rows}
                </tbody>
            </table>
        </div>
        
        {self._build_html_footer()}
    </div>
</body>
</html>
"""
        return html_content
    
    def cleanup_old_reports(self, retention_days: int = 30):
        """Clean up old report files"""
        import time
        
        cutoff_time = time.time() - (retention_days * 24 * 60 * 60)
        
        for report_file in self.reports_dir.glob('*'):
            if report_file.is_file() and report_file.stat().st_mtime < cutoff_time:
                try:
                    report_file.unlink()
                    self.logger.info(f"Cleaned up old report: {report_file}")
                except Exception as e:
                    self.logger.error(f"Error cleaning up {report_file}: {e}")
    
    def get_available_reports(self) -> List[Dict[str, Any]]:
        """Get list of available reports"""
        reports = []
        
        for report_file in self.reports_dir.glob('*'):
            if report_file.is_file():
                report_info = {
                    'filename': report_file.name,
                    'path': str(report_file),
                    'size': report_file.stat().st_size,
                    'created': datetime.fromtimestamp(report_file.stat().st_ctime).isoformat(),
                    'type': report_file.suffix[1:] if report_file.suffix else 'unknown'
                }
                reports.append(report_info)
        
        return sorted(reports, key=lambda x: x['created'], reverse=True)