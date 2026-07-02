@echo off
:: Navigate to the root directory
cd /d "%~dp0.."
echo Starting MCP Inspector...
npx -y @modelcontextprotocol/inspector .venv\Scripts\python.exe implementation/mcp_server.py
