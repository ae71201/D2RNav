@echo off
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cl /nologo /utf-8 /O2 /EHsc /std:c++20 "%~dp0probe.cpp" /Fo:probe.obj /Fe:probe.exe /link d3d12.lib dxgi.lib
