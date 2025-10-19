import json
from typing import List, Dict, Any

class DistrictHierarchy:
    def __init__(self, districts_data: List[Dict]):
        self.districts = districts_data
        
    def get_district_identifier(self, district: Dict) -> str:
        """Создает уникальный идентификатор для района"""
        name = district.get('name', '')
        center = district.get('center', [])
        if center and len(center) == 2:
            return f"{name}_{center[0]}_{center[1]}"
        return name
    
    def point_in_polygon(self, point: List[float], polygon: List[List[List[float]]]) -> bool:
        """
        Проверяет, находится ли точка внутри полигона
        """
        try:
            if not polygon or not polygon[0]:
                return False
                
            x, y = point
            n = len(polygon[0])
            inside = False
            
            p1x, p1y = polygon[0][0]
            for i in range(n + 1):
                p2x, p2y = polygon[0][i % n]
                if y > min(p1y, p2y):
                    if y <= max(p1y, p2y):
                        if x <= max(p1x, p2x):
                            if p1y != p2y:
                                xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                            if p1x == p2x or x <= xinters:
                                inside = not inside
                p1x, p1y = p2x, p2y
                
            return inside
        except:
            return False
    
    def is_subdistrict(self, parent: Dict, child: Dict) -> bool:
        """
        Проверяет, находится ли дочерний район внутри родительского
        """
        try:
            if parent == child:
                return False
                
            parent_boundary = parent.get('boundary', {}).get('coordinates', [])
            child_center = child.get('center', [])
            
            if not parent_boundary or not child_center or len(child_center) != 2:
                return False
                
            return self.point_in_polygon(child_center, parent_boundary)
        except:
            return False

def create_simple_hierarchy(districts_data):
    """
    Простая иерархия на основе общих паттернов в названиях
    """
    hierarchy = {}
    
    print("Анализ структуры данных...")
    if districts_data:
        sample = districts_data[0]
        print("Поля в данных:", list(sample.keys()))
    
    # Сначала группируем по общим корневым названиям
    root_districts = {}
    
    for district in districts_data:
        name = district.get('name', 'Unnamed')
        
        # Определяем корневое имя
        root_name = name
        
        # Убираем common suffixes
        suffixes = ['Phase', 'Frond', 'Villas', 'Residence', 'Community', 'Sector', 'District', 'Area']
        for suffix in suffixes:
            if f" {suffix}" in name:
                # Находим корневое имя до суффикса
                parts = name.split(f" {suffix}")
                if parts[0]:
                    root_name = parts[0].strip()
                    break
        
        # Если не нашли суффикс, пробуем другие паттерны
        if root_name == name:
            parts = name.split()
            if len(parts) > 2:
                # Берем первые 2-3 слова как корневое имя
                for i in range(2, 0, -1):
                    potential_root = ' '.join(parts[:i])
                    # Проверяем, есть ли уже такой корневой район
                    if any(potential_root in existing_root for existing_root in root_districts.keys()):
                        root_name = potential_root
                        break
        
        # Создаем идентификатор
        district_id = f"dist_{len(root_districts)}_{hash(name) % 10000:04d}"
        
        # Создаем или обновляем корневой район
        if root_name not in root_districts:
            root_districts[root_name] = {
                'id': district_id,
                'name': root_name,
                'center': district.get('center', []),
                'boundary': district.get('boundary', {}),
                'subdistricts': {}
            }
        
        # Добавляем как подрайон, если это не корневой район
        if name != root_name:
            subdistrict_id = f"sub_{len(root_districts[root_name]['subdistricts'])}_{hash(name) % 10000:04d}"
            root_districts[root_name]['subdistricts'][subdistrict_id] = {
                'id': subdistrict_id,
                'name': name,
                'center': district.get('center', []),
                'boundary': district.get('boundary', {})
            }
        else:
            # Обновляем данные корневого района
            root_districts[root_name]['center'] = district.get('center', [])
            root_districts[root_name]['boundary'] = district.get('boundary', {})
    
    # Конвертируем в нужный формат
    return {data['id']: data for data in root_districts.values()}

def create_enhanced_hierarchy(districts_data):
    """
    Улучшенная иерархия на основе анализа имен и ключевых слов
    """
    hierarchy = {}
    
    # Основные районы Дубая
    dubai_major_areas = [
        'Palm Jumeirah', 'Downtown Dubai', 'Dubai Marina', 'Jumeirah', 
        'Al Barsha', 'Business Bay', 'Dubai Hills', 'Arabian Ranches',
        'Jebel Ali', 'Al Furjan', 'Motor City', 'Sports City',
        'Jumeirah Village', 'Jumeirah Lakes Towers', 'JLT',
        'Dubai Creek', 'Deira', 'Bur Dubai', 'Karama', 'Satwa',
        'Discovery Gardens', 'International City', 'Silicon Oasis',
        'Production City', 'Academic City', 'Healthcare City'
    ]
    
    # Создаем основные узлы для известных районов
    major_nodes = {}
    for major_area in dubai_major_areas:
        major_id = f"major_{hash(major_area) % 10000:04d}"
        major_nodes[major_area] = {
            'id': major_id,
            'name': major_area,
            'center': [],
            'boundary': {},
            'subdistricts': {}
        }
    
    # Распределяем районы по основным узлам
    for district in districts_data:
        name = district.get('name', 'Unnamed')
        district_id = f"dist_{hash(name) % 100000:05d}"
        
        # Ищем подходящий основной район
        parent_node = None
        for major_area in dubai_major_areas:
            if major_area.lower() in name.lower():
                parent_node = major_nodes[major_area]
                break
        
        # Если не нашли, создаем новый узел
        if parent_node is None:
            hierarchy[district_id] = {
                'id': district_id,
                'name': name,
                'center': district.get('center', []),
                'boundary': district.get('boundary', {}),
                'subdistricts': {}
            }
        else:
            # Добавляем как подрайон
            parent_node['subdistricts'][district_id] = {
                'id': district_id,
                'name': name,
                'center': district.get('center', []),
                'boundary': district.get('boundary', {})
            }
    
    # Добавляем основные узлы в иерархию
    for major_node in major_nodes.values():
        if major_node['subdistricts']:  # Только если есть подрайоны
            hierarchy[major_node['id']] = major_node
    
    return hierarchy

def process_districts_hierarchy(json_data: List[Dict]) -> Dict:
    """
    Основная функция для обработки районов
    """
    print("Строим иерархию районов...")
    
    # Проверяем структуру данных
    if not json_data:
        return {'hierarchy': {}, 'flat_hierarchy': {}, 'root_districts': []}
    
    # Пробуем улучшенный метод
    try:
        hierarchy = create_enhanced_hierarchy(json_data)
        print("Успешно использован улучшенный метод на основе анализа имен")
    except Exception as e:
        print(f"Ошибка в улучшенном методе: {e}")
        # Создаем базовую структуру как запасной вариант
        hierarchy = {}
        for i, district in enumerate(json_data):
            district_id = f"dist_{i:04d}"
            hierarchy[district_id] = {
                'id': district_id,
                'name': district.get('name', f'District_{i}'),
                'center': district.get('center', []),
                'boundary': district.get('boundary', {}),
                'subdistricts': {}
            }
    
    # Создаем плоскую структуру для удобства
    flat_hierarchy = {}
    
    def flatten_traverse(node, path=None):
        if path is None:
            path = []
            
        current_path = path + [node['name']]
        flat_hierarchy[node['id']] = {
            'full_path': ' -> '.join(current_path),
            'path': current_path,
            'is_leaf': len(node.get('subdistricts', {})) == 0,
            'center': node.get('center', []),
            'boundary': node.get('boundary', {})
        }
        
        for subdistrict in node.get('subdistricts', {}).values():
            flatten_traverse(subdistrict, current_path)
    
    for root in hierarchy.values():
        flatten_traverse(root)
    
    # Находим корневые районы (те, у которых есть подрайоны)
    root_districts = []
    for district in hierarchy.values():
        subdistricts_count = len(district.get('subdistricts', {}))
        if subdistricts_count > 0:
            root_districts.append({
                'id': district['id'],
                'name': district['name'],
                'center': district.get('center', []),
                'boundary': district.get('boundary', {}),
                'subdistrict_count': subdistricts_count
            })
    
    print(f"Найдено {len(root_districts)} корневых районов с подрайонами")
    print(f"Всего записей в плоской иерархии: {len(flat_hierarchy)}")
    
    return {
        'hierarchy': hierarchy,
        'flat_hierarchy': flat_hierarchy,
        'root_districts': root_districts
    }

def analyze_data_structure(districts_data):
    """Анализирует структуру данных"""
    print("\n=== АНАЛИЗ СТРУКТУРЫ ДАННЫХ ===")
    print(f"Всего элементов: {len(districts_data)}")
    
    if districts_data:
        sample = districts_data[0]
        print("Поля в данных:", list(sample.keys()))
        
        # Показываем несколько примеров
        print("\nПримеры названий районов:")
        for i in range(min(5, len(districts_data))):
            district = districts_data[i]
            name = district.get('name', 'No Name')
            center = district.get('center', [])
            boundary = district.get('boundary', {})
            print(f"  {i+1}. {name}")
            print(f"     Центр: {center}")
            print(f"     Граница: {list(boundary.keys()) if boundary else 'Нет'}")

def main():
    try:
        # Загрузка вашего JSON
        print("Загрузка данных...")
        with open('/home/t2g/Codes/work/qas_property/districts.json', 'r', encoding='utf-8') as f:
            districts_data = json.load(f)
        
        print(f"Загружено {len(districts_data)} районов")
        
        # Анализируем структуру данных
        analyze_data_structure(districts_data)
        
        # Обработка данных
        result = process_districts_hierarchy(districts_data)
        
        # Сохраняем результат
        output_file = 'dubai_districts_hierarchy.json'
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        # Выводим корневые районы (самые крупные)
        print(f"\nТоп-20 корневых районов по количеству подрайонов:")
        sorted_roots = sorted(result['root_districts'], key=lambda x: x['subdistrict_count'], reverse=True)[:20]
        for district in sorted_roots:
            print(f"- {district['name']} (подрайонов: {district['subdistrict_count']})")
        
        # Примеры полных путей
        print(f"\nПримеры полных путей (первые 10):")
        flat_items = list(result['flat_hierarchy'].items())
        for district_id, info in flat_items[:10]:
            print(f"  {info['full_path']}")
            
        print(f"\nРезультат сохранен в {output_file}")
        
    except FileNotFoundError:
        print("Ошибка: Файл dubai_districts.json не найден")
        print("Убедитесь, что файл находится в правильной директории")
    except json.JSONDecodeError as e:
        print(f"Ошибка чтения JSON: {e}")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()