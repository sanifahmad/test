@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
title Highrise Music System
color 0b
echo =======================================================
echo     Starting Highrise Music System Automator
echo =======================================================
python start_system.py
pause
