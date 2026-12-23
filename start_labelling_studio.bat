@echo off
cd /d C:\Projects\idea-bridge
echo Starting Idea Bridge Blind Labelling Studio on http://localhost:8502 ...
"C:\Users\Dell\anaconda3\envs\idea_bridge\python.exe" -m streamlit run scripts\label_studio.py --server.port 8502
pause
