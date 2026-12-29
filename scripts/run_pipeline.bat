@echo off
chcp 65001 >nul
cd /d %~dp0..
set PYTHONPATH=src
rem Sua danh sach ma o dong duoi, hoac de trong de dung config\watchlist.yaml
set TICKERS=DHC,BCM
rem Pham vi CTCK bo sung: all = toan bo 28 CTCK, auto = chi verified_seed
set BROKER_SOURCES=all
python -m pip install -r requirements.txt
python -m pip install -r requirements-optional.txt
python -m report_intel.cli doctor
rem Selenium click phan trang that va fallback tai JS nhu ban Tkinter goc (can Chrome)
python -m report_intel.cli pipeline --tickers %TICKERS% --selenium --max-per-ticker 10 --broker-sources %BROKER_SOURCES%
echo.
echo Xong. Brief va ho so giong van nam trong thu muc knowledge\
pause
