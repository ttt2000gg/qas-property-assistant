# Сборка Docker образа
sudo docker image build -t qas:0.1 .

# Запуск сервиса Backend
docker run --rm --network host --name qas-service --volume ./:/qas --volume /va/log/qas:/var/log/qas qas:0.1

