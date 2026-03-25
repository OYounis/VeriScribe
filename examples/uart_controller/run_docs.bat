@echo off
REM run_docs.bat — Build VeriScribe documentation for the UART Controller example (Windows)
REM
REM Usage:
REM   run_docs.bat                     Build HTML + Markdown (default)
REM   run_docs.bat --format html       HTML only
REM   run_docs.bat --format pdf        PDF only (requires WeasyPrint)
REM   run_docs.bat --verbose           Show detailed build log
REM   run_docs.bat --serve             Build then open a live-reload dev server
REM   run_docs.bat --lint              Show documentation-coverage report only
REM
REM Prerequisites:
REM   pip install veriscribe
REM   npm install -g wavedrom-cli                    (optional)
REM   npm install -g @mermaid-js/mermaid-cli         (optional)

setlocal EnableDelayedExpansion

cd /d "%~dp0"

REM ── Defaults ──────────────────────────────────────────────────────────────────
set FORMAT=html,markdown
set VERBOSE=0
set SERVE=0
set LINT=0

REM ── Parse arguments ───────────────────────────────────────────────────────────
:parse_args
if "%~1"=="" goto check_veriscribe
if "%~1"=="--format"  ( set FORMAT=%~2 & shift & shift & goto parse_args )
if "%~1"=="--verbose" ( set VERBOSE=1  & shift & goto parse_args )
if "%~1"=="--serve"   ( set SERVE=1    & shift & goto parse_args )
if "%~1"=="--lint"    ( set LINT=1     & shift & goto parse_args )
if "%~1"=="--help"    goto show_help
if "%~1"=="-h"        goto show_help
echo Unknown option: %~1
exit /b 1

:show_help
type "%~f0" | findstr /b "REM"
exit /b 0

REM ── Check veriscribe ──────────────────────────────────────────────────────────
:check_veriscribe
where veriscribe >nul 2>&1
if errorlevel 1 (
    echo ERROR: 'veriscribe' not found on PATH.
    echo Install it with:  pip install veriscribe
    exit /b 1
)

for /f "tokens=*" %%v in ('veriscribe version 2^>nul') do (
    echo Using %%v
    goto :version_done
)
:version_done

REM ── Lint mode ─────────────────────────────────────────────────────────────────
if "%LINT%"=="1" (
    echo.
    echo Running documentation coverage lint...
    veriscribe lint
    exit /b %errorlevel%
)

REM ── Build ─────────────────────────────────────────────────────────────────────
echo.
echo Building UART Controller documentation...
echo   Format  : %FORMAT%
echo   Output  : .\docs
echo.

set EXTRA_ARGS=
if "%VERBOSE%"=="1" set EXTRA_ARGS=--verbose

veriscribe build --format %FORMAT% %EXTRA_ARGS%

if errorlevel 1 (
    echo.
    echo Build failed. Run with --verbose for details.
    exit /b 1
)

echo.
echo Documentation written to: %~dp0docs

REM ── Serve mode ────────────────────────────────────────────────────────────────
if "%SERVE%"=="1" (
    echo.
    echo Starting live-reload development server...
    veriscribe serve --port 8080
)

endlocal
