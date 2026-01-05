@echo off
echo Starting Streamlit App...
cd /d %~dp0
streamlit run streamlit_app.py --server.port 8501
pause
