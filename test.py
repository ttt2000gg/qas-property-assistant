import pandas as pd

data_house = []
data_location = []
data_price = []
data_area = []
data_phone = []
data_link = []
data = {
    'Property type:': data_house,
    'Location:': data_location,
    'Price:': data_price,
    'Area:': data_area,
    'Phone number:': data_phone,
    'Link:': data_link
}

def load_data_from_excel(file_path):
    try:
        df = pd.read_excel(file_path)
        data['Property type:'] = df['Property type:'].tolist()
        data['Location:'] = df['Location:'].tolist()
        data['Price:'] = df['Price:'].tolist()
        data['Area:'] = df['Area:'].tolist()
        data['Phone number:'] = df['Phone number:'].tolist()
        data['Link:'] = df['Link:'].tolist()
        globals().update({
            'data_house': data['Property type:'],
            'data_location': data['Location:'],
            'data_price': data['Price:'],
            'data_area': data['Area:'],
            'data_phone': data['Phone number:'],
            'data_link': data['Link:']
        })
        print("Данные успешно загружены!")
        return True
    except Exception as e:
        print(f"Произошла ошибка при чтении файла: {e}")
        return False

if __name__ == "__main__":
    file_path = '/home/t2g/Codes/work/qas_property/temp_Dubai_Full--2025-06-29.xlsx'  # Укажите путь к вашему файлу Excel
    load_data_from_excel(file_path)
    print("Первые 5 записей:")
    for key in data:
        print(f"{key}: {data[key][:5]}")