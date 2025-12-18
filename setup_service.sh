#!/bin/bash
echo "Setting up RTMP Monitor service..."

# Create service file
sudo bash -c 'cat > /etc/systemd/system/rtmp-monitor.service <<EOF
[Unit]
Description=RTMP Monitor (Django management command)
After=network-online.target

[Service]
User=adminboli
WorkingDirectory=/srv/django/BOLINET_TEC
EnvironmentFile=/srv/django/BOLINET_TEC/.env
Environment="PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ExecStart=/srv/django/BOLINET_TEC/.venv/bin/python manage.py rtmp_monitor
Restart=always
RestartSec=5
StandardOutput=append:/srv/django/BOLINET_TEC/logs/rtmp_monitor.log
StandardError=append:/srv/django/BOLINET_TEC/logs/rtmp_monitor.log

[Install]
WantedBy=multi-user.target
EOF'

echo "Service file created."

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable --now rtmp-monitor
sudo systemctl status rtmp-monitor
