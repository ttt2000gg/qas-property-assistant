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

#### Запуск telegram-bot

`sudo -i`
`cd /var/qas`
`ln -s /var/qas/etc/systemd/system/qas-telegram-bot.service /etc/systemd/system/qas-telegram-bot.service`
`systemctl daemon-reload`
`systemctl enable qas-telegram-bot.service`
`systemctl start qas-telegram-bot.service`

#### Настройуа cron

`...`
`yum install -y cronie`
`cp etc/crontab /etc/`
`systemctl reload crond.service`

#### Запуск shmurik на пустом сервере (см. запуск бэкенда)

`...`
`ln -s /var/qas/etc/systemd/system/qas-shmurik.service /etc/systemd/system/qas-shmurik.service`
`systemctl daemon-reload`

qas-shmurik запуститься по расписанию в cron

#### Скопировать hiddify proxy сервис (стартует автоматом при старте shmurik)

`...`
`ln -s /var/qas/etc/systemd/system/hiddify.service /etc/systemd/system/hiddify.service`
`systemctl daemon-reload`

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

#### Запуск дополнительных утилит для обработки файлов в папке `excel_data`

Внимание!!! Запускать строго в этой последовательности!!!

1. `docker run --network host --name qas-fix-anal --volume /var/qas/:/qas --volume /var/log/qas:/var/log/qas qas:0.1 python shmurik_fix_anal.py`
2. `docker run --network host --name qas-fix-region --volume /var/qas/:/qas --volume /var/log/qas:/var/log/qas qas:0.1 python shmurik_fix_region.py`

После запуска этих команд докер контейнеры остаются в системе и следующий запуск нужно делать так:

1. `docker start qas-fix-anal`
1. `docker start qas-fix-region`

Чтобы проверить, есть ли эти контейнеры в списке, выполнить команду:

`docker ps -a`
`CONTAINER ID   IMAGE                          COMMAND                  CREATED     STATUS          PORTS   NAMES`
`f01d1c6039aa   qas:0.1                        "python backend.py"      26 minutes ago   Up 26 minutes                       qas-service`
`9f2923d77143   nginx:qas-stable-alpine-slim   "/docker-entrypoint.…"   26 minutes ago   Up 26 minutes                       nginx-service`
`2e7d3c925f50   qas:0.1                        "python shmurik_fix_…"   15 hours ago     Exited (0) 15 hours ago             qas-fix-region`
`4066e9104fd2   qas:0.1                        "python shmurik_fix_…"   15 hours ago     Exited (0) 15 hours ago             qas-fix-anal`
`
Создать архив базы данных и загрузить локально:

`tar -czf csv_data.tgz csv_data/`
`scp 44.236.73.58:/var/qas/csv_data.tgz .`
`tar xzf csv_data.tgz`

Отправить файл на сервер:
`scp -i ~/.ssh/id_ed25519 ~/Codes/work/qas_property/csv_data/2025-10-16.csv root@44.236.73.58:/var/qas/csv_data/`
