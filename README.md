# Сборка Docker образа
sudo docker image build -t qas:0.1 .

# Запуск сервиса Backend
sudo docker run --rm --network host --name qas-service --volume ./:/qas --volume /var/log/qas:/var/log/qas qas:0.1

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