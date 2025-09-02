#### Сборка Docker образа

`sudo docker image build -t qas:0.1 .`

#### Запуск сервиса Backend

`sudo docker run --rm --network host --name qas-service --volume ./:/qas --volume /var/log/qas:/var/log/qas qas:0.1`

#### Запуск сервиса shmurik_full в 02:00 по Дубайскому времени

`sudo docker run --rm --network host --name qas-shmurik --volume ./:/qas --volume /var/log/qas:/var/log/qas qas:0.1 python shmurik_full.py`

#### Запуск backend на пустом сервере

`sudo -i`
`cd /var`
`git clone git@github.com:ttt2000gg/qas-property-assistant.git`
`ln -s qas-property-assistant qas`
`cd ./qas`
`ln -s /var/qas/etc/systemd/system/qas-backend.service /etc/systemd/system/qas-backend.service`
`systemctl daemon-reload`
`systemctl enable qas-backend.service`
`systemctl start qas-backend.service`

#### Запуск shmurik на пустом сервере (см. запуск бэкенда)

`...`
`ln -s /var/qas/etc/systemd/system/qas-shmurik.service /etc/systemd/system/qas-shmurik.service`
`systemctl daemon-reload`

Запустить shmurik один раз как указано ниже.
Дальше оно само будет работать.

`docker run -e no_proxy="localhost,127.0.0.0/8,::1" \`
`-e NO_PROXY="localhost,127.0.0.0/8,::1" \`
`-e ftp_proxy="http://127.0.0.1:12334/" \`
`-e https_proxy="http://127.0.0.1:12334/" \`
`-e FTP_PROXY="http://127.0.0.1:12334/" \`
`-e HTTPS_PROXY="http://127.0.0.1:12334/" \`
`-e HTTP_PROXY="http://127.0.0.1:12334/" \`
`-e http_proxy="http://127.0.0.1:12334/" \`
`-e ALL_PROXY="socks://127.0.0.1:12334/" \`
`-e all_proxy="socks://127.0.0.1:12334/" \`
`--network host --name qas-shmurik --volume /var/qas/:/qas \`
`--volume /var/log/qas:/var/log/qas qas:0.1 python shmurik_full.py`

#### Скопировать hiddify proxy сервис (стартует автоматом при старте shmurik)

`...`
`ln -s /var/qas/etc/systemd/system/hiddify.service /etc/systemd/system/hiddify.service`
`systemctl daemon-reload`

#### Настроить cron

`...`
`yum install -y cronie`
`cp etc/crontab /etc/`

#### Установка Nginx

`...`
`cd etc/nginx`
`mkdir /var/log/nginx`
`cp <PATH_TO _.qas-property.me_private_key.key> etc/nginx`
`docker image build -t nginx:qas-stable-alpine-slim .`
`rm -f etc/nginx/_.qas-property.me_private_key.key`
`ln -s /var/qas/etc/systemd/system/nginx.service /etc/systemd/system/nginx.service`
`systemctl daemon-reload`
`systemctl enable nginx.service`
`systemctl start nginx.service`

#### Обновление кода на сервере

`ssh 44.236.73.58`
`sudo -i`
`cd /var/qas`
`git pull`
`systemctl restart qas-backend.service`
