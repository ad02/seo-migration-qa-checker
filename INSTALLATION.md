# Installation Guide

Complete step-by-step installation instructions for the SEO Migration QA Checker.

## 🖥️ System Requirements

### Minimum Requirements
- **Operating System**: Windows 10, macOS 10.14+, or Linux (Ubuntu 18.04+)
- **Python**: Version 3.8 or higher
- **RAM**: 4GB minimum, 8GB recommended
- **Storage**: 1GB free space for tool and data
- **Internet**: Stable connection for website crawling

### Recommended Requirements
- **RAM**: 8GB or more for large website scanning
- **Storage**: 5GB+ for multiple site analysis and reports
- **CPU**: Multi-core processor for faster scanning

## 📥 Step 1: Download Python

If you don't have Python installed:

### Windows
1. Go to [python.org/downloads](https://www.python.org/downloads/)
2. Download **Python 3.8+** (latest version recommended)
3. **IMPORTANT**: Check "Add Python to PATH" during installation
4. Follow the installation wizard

### macOS
**Option 1: Official Installer**
1. Go to [python.org/downloads](https://www.python.org/downloads/)
2. Download Python for macOS
3. Run the installer

**Option 2: Homebrew** (if you have it)
```bash
brew install python
```

### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install python3 python3-pip
```

### Linux (CentOS/RHEL)
```bash
sudo yum update
sudo yum install python3 python3-pip
```

## ✅ Step 2: Verify Python Installation

Open terminal/command prompt and run:

```bash
python --version
```

Or on some systems:
```bash
python3 --version
```

You should see something like: `Python 3.8.10` or higher.

**If you see an error**: Python isn't in your PATH. Try:
- Reinstalling Python with "Add to PATH" checked
- Using `python3` instead of `python`
- Restarting your terminal/command prompt

## 📦 Step 3: Install Required Packages

The tool needs a few Python packages. Install them with:

```bash
pip install requests beautifulsoup4 lxml pyyaml
```

Or on some systems:
```bash
pip3 install requests beautifulsoup4 lxml pyyaml
```

### If pip is not found:
**Windows**: Try `py -m pip install requests beautifulsoup4 lxml pyyaml`
**macOS/Linux**: Try `python3 -m pip install requests beautifulsoup4 lxml pyyaml`

## 🛠️ Step 4: Download and Setup the Tool

1. **Extract the tool** to a folder on your computer (e.g., `C:\SEO-Tools\` or `/home/user/seo-tools/`)

2. **Open terminal/command prompt** in the tool folder

### Windows
- Navigate to the folder in File Explorer
- Hold Shift + Right-click in the folder
- Select "Open PowerShell window here" or "Open command window here"

### macOS
- Open Terminal
- Type `cd ` (with a space) and drag the folder into Terminal
- Press Enter

### Linux
- Open Terminal
- Use `cd /path/to/SEO-Migration-QA-Checker`

## ⚙️ Step 5: Configure Your Sites

1. **Open** `config/config.yaml` in a text editor
2. **Add your website URLs**:

```yaml
sites:
  - 'https://yourwebsite.com'
  - 'https://anothersite.com'
```

3. **Save the file**

## 🚀 Step 6: Test the Installation

Run the tool to make sure everything works:

```bash
python seo_qa_checker.py --version
```

You should see: `SEO Migration QA Checker v1.0.0`

## 🎯 Step 7: First Run

Try running the tool:

```bash
python seo_qa_checker.py
```

You should see the welcome screen and menu options.

## 🔧 Troubleshooting Installation

### Python Command Not Found

**Windows**:
```bash
# Try these alternatives:
py seo_qa_checker.py
python3 seo_qa_checker.py
```

**macOS/Linux**:
```bash
# Try these alternatives:
python3 seo_qa_checker.py
/usr/bin/python3 seo_qa_checker.py
```

### Permission Errors

**Windows**: Run Command Prompt as Administrator
**macOS/Linux**: Use `sudo` if needed, or check file permissions

### Package Installation Fails

**Try upgrading pip first**:
```bash
pip install --upgrade pip
```

**Then install packages**:
```bash
pip install requests beautifulsoup4 lxml pyyaml
```

**If still failing, try**:
```bash
pip install --user requests beautifulsoup4 lxml pyyaml
```

### SSL Certificate Errors

If you get SSL/certificate errors during crawling:

1. **Update certificates**:
   - Windows: Update Windows
   - macOS: Update macOS
   - Linux: `sudo apt update && sudo apt upgrade ca-certificates`

2. **Try with different Python SSL settings** (add to config.yaml):
   ```yaml
   # Add this section if you have SSL issues
   ssl_verify: false  # Only for testing, not recommended for production
   ```

### Memory Issues

If the tool crashes with memory errors:

1. **Reduce the number of sites** in config.yaml
2. **Lower max_pages**:
   ```yaml
   max_pages: 500  # Reduce from default 1000
   ```
3. **Increase crawl_delay**:
   ```yaml
   crawl_delay: 2  # Increase from default 1
   ```

### Slow Performance

1. **Increase crawl delays**:
   ```yaml
   crawl_delay: 2  # Be more respectful to servers
   ```

2. **Reduce concurrent processing**:
   ```yaml
   max_pages: 500  # Scan fewer pages
   ```

3. **Test with one site first**:
   ```yaml
   sites:
     - 'https://yourfastestsite.com'  # Test with your fastest site
   ```

## 📂 Directory Structure After Installation

```
SEO-Migration-QA-Checker/
├── seo_qa_checker.py          # ✅ Main application
├── config/
│   └── config.yaml            # ✅ Edit this with your sites
├── src/                       # ✅ Source code (don't modify)
├── data/                      # ⏳ Created when you run scans
├── logs/                      # ⏳ Created when you run scans
└── README.md                  # 📖 Documentation
```

## 🔄 Updating the Tool

To update to a newer version:

1. **Backup your configuration**:
   - Copy `config/config.yaml` to a safe location

2. **Download the new version**

3. **Replace old files** with new ones

4. **Restore your configuration**:
   - Copy your saved `config.yaml` back to `config/`

5. **Test the new version**:
   ```bash
   python seo_qa_checker.py --version
   ```

## ✅ Installation Complete!

You're ready to start using the SEO Migration QA Checker!

### Next Steps:
1. 📖 Read the [README.md](README.md) for usage instructions
2. ⚙️ Configure your sites in `config/config.yaml`
3. 🚀 Run your first baseline scan before migration
4. 🔄 Perform your RankMath → SEOPress migration
5. ✅ Run validation scan to check results

### Quick Start Command:
```bash
python seo_qa_checker.py
```

**Happy SEO Migrating! 🎉**