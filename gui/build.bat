@echo off
rem Builds build\coil_gcode.exe (generator) and build\coilWinderGui.exe (interface) with MSVC,
rem then runs the parity test. Double-click it, or run it from any command window.
setlocal
cd /d "%~dp0.."
where cl >nul 2>nul
if not errorlevel 1 goto :build
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR goto :novs
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul
where cl >nul 2>nul
if errorlevel 1 goto :novs
:build
if not exist build mkdir build
echo Building the generator (build\coil_gcode.exe)...
cl /nologo /O2 /std:c++17 /EHsc /W4 /Fe:build\coil_gcode.exe /Fo:build\ generator\coil_gcode.cpp
if errorlevel 1 goto :fail
echo Building the interface (build\coilWinderGui.exe)...
cl /nologo /O2 /std:c++17 /EHsc /W4 /DUNICODE /D_UNICODE /Fe:build\coilWinderGui.exe /Fo:build\ gui\coilWinderGui.cpp user32.lib gdi32.lib comdlg32.lib shell32.lib /link /SUBSYSTEM:WINDOWS
if errorlevel 1 goto :fail
where python >nul 2>nul
if errorlevel 1 goto :done
echo Checking the C++ generator against the Python one...
python tests\parity_test.py --cpp build\coil_gcode.exe > build\parity_test.log
if errorlevel 1 goto :parityfail
for /f "delims=" %%l in ('findstr /c:"checks passed" build\parity_test.log') do echo   %%l
:done
echo.
echo Done. Start build\coilWinderGui.exe
goto :end
:parityfail
echo PARITY TEST FAILED - see build\parity_test.log. Do not use this build.
goto :fail2
:novs
echo Visual Studio C++ build tools were not found.
:fail
echo BUILD FAILED
:fail2
if "%~1"=="" pause
exit /b 1
:end
if "%~1"=="" pause
exit /b 0
