# Сборка Docker образа
sudo docker image build -t qas:0.1 .

# Запуск сервиса Backend
sudo docker run --rm --network host --name qas-service --volume ./:/qas --volume /var/log/qas:/var/log/qas qas:0.1

# Запуск сервиса shmurik_full в 02:00 по Дубайскому времени
sudo docker run --rm --network host --name qas-shmurik --volume ./:/qas --volume /va/log/qas:/var/log/qas qas:0.1 python shmurik_full.py

# Запуск backend на пустом сервере
sudo -i
cd /var
git clone git@github.com:ttt2000gg/qas-property-assistant.git
ln -s qas-property-assistant qas
cd ./qas
cp qas-backend.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable qas-backend.service
systemctl start qas-backend.service