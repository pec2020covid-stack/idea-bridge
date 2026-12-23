@echo off
REM Opens the Idea Bridge project in VS Code and starts the app. Double-click to run.
cd /d C:\Projects\idea-bridge
call C:\Users\Dell\anaconda3\Scripts\activate.bat idea_bridge
call "C:\Users\Dell\AppData\Local\Programs\Microsoft VS Code\bin\code.cmd" C:\Projects\idea-bridge
streamlit run app.py
