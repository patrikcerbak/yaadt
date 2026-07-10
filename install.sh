#!/bin/bash

# ask the user for their API base URL and key
read -rp "Enter API base URL: " BASE_URL
read -rp "Enter API key: " API_KEY

# create a Python environment
python3 -m venv ~/.local/lib/yaadt
source ~/.local/lib/yaadt/bin/activate
pip install openai-agents

# copy yaadt files
cp yaadt.py ~/.local/lib/yaadt/.
sed -i "s|<BASE_URL>|${BASE_URL}|; s|<API_KEY>|${API_KEY}|" ~/.local/lib/yaadt/yaadt.py
chmod +x yaadt
cp yaadt ~/.local/bin/.

