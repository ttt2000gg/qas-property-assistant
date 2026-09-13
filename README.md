# QAS Property Assistant

> **Automated Real Estate Data Scraping & Production Analytics Engine**

Production-ready A service system for the automated collection, parsing, and processing of real estate data, and its distribution via a Telegram bot. The project is deployed on a Linux server using containerization and system services.

---

## Tech Stack & Infrastructure

* **Core:** Python 3.10+ (Data Scraping, Processing Scripts, Backend Services)
* **Web & Proxy Server:** Nginx (Reverse Proxy, SSL Termination), Hiddify Proxy
* **Containerization:** Docker
* **Process & Task Management:** Systemd Services, Cron (Cronie)
* **Bot & Alerts:** Telegram Bot API
* **Environment:** Linux (CentOS / RHEL-based), Bash, Git

---

## System Architecture & Services

The system consists of the following components:
* **`qas-backend.service`** — primary server-side backend service.
* **`qas-telegram-bot.service`** — Telegram bot for interaction and notifications.
* **`qas-shmurik.service`** — data collection and processing module (launched via a Cron schedule).
* **`nginx-service`** — web server for proxying requests and securing connections.

---

## Deployment & Administration Guide

### 1. Docker Build & Base Operations

**Building the application image:**
sudo docker image build -t qas:0.1 .

**Starting the backend service:**
sudo docker run --rm --network host --name qas-service \
  --volume ./:/qas \
  --volume /var/log/qas:/var/log/qas \
  qas:0.1

**Launch of the shmurik_full service:**
sudo docker run --rm --network host --name qas-shmurik \
  --volume ./:/qas \
  --volume /var/log/qas:/var/log/qas \
  qas:0.1 python shmurik_full.py

### 2. Server Setup (Systemd Services & Cron)

**Initial setup on a clean server:**
sudo -i
cd /var
git clone git@github.com:ttt2000gg/qas-property-assistant.git
ln -s qas-property-assistant qas
cd ./qas

**Configuring the Backend Service:**
ln -s /var/qas/etc/systemd/system/qas-backend.service /etc/systemd/system/qas-backend.service
systemctl daemon-reload
systemctl enable qas-backend.service
systemctl start qas-backend.service

**Configuring the Telegram Bot service:**
ln -s /var/qas/etc/systemd/system/qas-telegram-bot.service /etc/systemd/system/qas-telegram-bot.service
systemctl daemon-reload
systemctl enable qas-telegram-bot.service
systemctl start qas-telegram-bot.service

**Configuring Shmurik (scheduled execution via Cron):**
ln -s /var/qas/etc/systemd/system/qas-shmurik.service /etc/systemd/system/qas-shmurik.service
systemctl daemon-reload

**Cron configuration:**
yum install -y cronie
cp etc/crontab /etc/
systemctl reload crond.service

**Connecting Hiddify Proxy (starts automatically when shmurik starts):**
ln -s /var/qas/etc/systemd/system/hiddify.service /etc/systemd/system/hiddify.service
systemctl daemon-reload

### 3. Nginx Setup
cd etc/nginx
mkdir -p /var/log/nginx
cp <PATH_TO_.qas-property.me_private_key.key> etc/nginx/

docker image build -t nginx:qas-stable-alpine-slim .
rm -f etc/nginx/_.qas-property.me_private_key.key

ln -s /var/qas/etc/systemd/system/nginx.service /etc/systemd/system/nginx.service
systemctl daemon-reload
systemctl enable nginx.service
systemctl start nginx.service

### 4. Data Processing Pipelines (excel_data)

**Initial startup:**
docker run --network host --name qas-fix-anal --volume /var/qas/:/qas --volume /var/log/qas:/var/log/qas qas:0.1 python shmurik_fix_anal.py
docker run --network host --name qas-fix-region --volume /var/qas/:/qas --volume /var/log/qas:/var/log/qas qas:0.1 python shmurik_fix_region.py

**After running these commands, the Docker containers remain on the system. Subsequent runs are performed as follows:**
docker start qas-fix-anal
docker start qas-fix-region

**Checking container availability and status:**
docker ps -a

**(After a code change, the database is now stored in JSON format.)**

### 5. Deployment Updates & Data Backup

**Updating code on the server:**
ssh 44.236.73.58
sudo -i
cd /var/qas
git pull
systemctl restart qas-backend.service

**Creating and downloading a database archive locally:**
# On the server:
tar -czf csv_data.tgz csv_data/

# Locally:
scp 44.236.73.58:/var/qas/csv_data.tgz .
tar xzf csv_data.tgz

**Uploading the updated file to the server:**
scp -i ~/.ssh/id_ed25519 ~/Codes/work/qas_property/csv_data/2025-10-16.csv root@44.236.73.58:/var/qas/csv_data/

