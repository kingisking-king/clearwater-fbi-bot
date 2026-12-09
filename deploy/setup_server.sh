#!/bin/bash
# Run ON the free Linux server (Oracle Cloud / Google Cloud, Ubuntu) after uploading the FBIBot folder to ~/FBIBot.
#   bash ~/FBIBot/deploy/setup_server.sh
# Installs Python, the bot's packages, and a system service that starts on boot and restarts on crash.
set -e
cd ~/FBIBot
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv fonts-dejavu-core
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
sudo tee /etc/systemd/system/fbi-bot.service >/dev/null <<EOF
[Unit]
Description=Clearwater FBI Discord bot
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
WorkingDirectory=$HOME/FBIBot
ExecStart=$HOME/FBIBot/venv/bin/python -m fbi.main
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now fbi-bot
echo "Done. Check it with:  sudo journalctl -u fbi-bot -f"
