@echo off
rem Chạy crawl riêng nguồn này; tham số truyền thẳng cho lệnh crawl.
cd /d "%~dp0..\.."
python -m report_intel.cli crawl --source mirae_asset %*
