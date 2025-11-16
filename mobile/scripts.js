/* ===========================
  Unified scripts for index.html and analyst.html
  - All behaviors are guarded: code runs only if relevant DOM nodes exist.
  - Map-related logic executes only when #map exists.
  - Analyst page logic executes only when its elements exist.
  =========================== */

(function globalScope() {
  'use strict';

  /* =========================
      Utilities
      ========================= */
  function safeEl(id) { return document.getElementById(id); }

  /* =========================
    MAP (index.html)
    Wrap in check: only run if #map exists
    ========================= */
  if (document.getElementById('map')) {
    // All variables scoped to this block
    (function mapModule(){
      const map = L.map('map', {
        preferCanvas: true,
        zoomControl: false,
        attributionControl: false,
        // ИЗМЕНЕНИЕ: Новые границы только для Дубая
        maxBounds: L.latLngBounds(
          L.latLng(24.8, 55.0),   // Юго-западная точка (нижний левый угол)
          L.latLng(25.4, 55.6)    // Северо-восточная точка (верхний правый угол)
        ),
        maxBoundsViscosity: 1.0 
      }).setView([25.2048, 55.2708], 11); // Центр Дубая
  
      L.control.zoom({ position: 'topright' }).addTo(map);
      // ИЗМЕНЕНИЕ: Увеличиваем минимальный zoom для лучшего отображения Дубая
      map.setMinZoom(10);
      map.setMaxZoom(19);
      
      // Остальной код остается без изменений...
      map.on('drag', function() {
        map.panInsideBounds(map.options.maxBounds, { animate: false });
      });
  
      L.tileLayer('https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: 'abcd',
        maxZoom: 19
      }).addTo(map);
  
      // State
      let districts = [];
      let districtLayers = [];
      let highlightedDistricts = [];
      let drawnRectangle = null;
      let autoCompleteJS = null;
  
      const drawRectBtn = document.getElementById('draw-rect-btn');
      const clearBtn = document.getElementById('clear-btn');
      const searchButton = document.getElementById('search-button');
      const locateBtn = document.getElementById('locate-btn');
      const spinner = document.getElementById('spinner');
  
      /* Helpers to avoid errors when elements are missing */
      function setDisplayIfExists(el, val) { if (el) el.style.display = val; }
  
      function convertGeoJSONCoords(geojsonCoords) {
        if (!geojsonCoords) return [];
        if (Array.isArray(geojsonCoords[0]) && Array.isArray(geojsonCoords[0][0])) {
          return geojsonCoords.map(polygon => polygon.map(coord => [coord[1], coord[0]]));
        }
        return geojsonCoords.map(coord => [coord[1], coord[0]]);
      }
  
      function calculatePolygonArea(coordinates) {
        // Вычисляем площадь полигона в условных единицах
        if (!coordinates || coordinates.length === 0) return 0;
        
        let area = 0;
        const coords = coordinates[0]; // Берем внешнее кольцо полигона
        
        for (let i = 0; i < coords.length - 1; i++) {
          const [x1, y1] = coords[i];
          const [x2, y2] = coords[i + 1];
          area += (x1 * y2 - x2 * y1);
        }
        
        return Math.abs(area) / 2;
      }
  
      function isPolygonInsidePolygon(innerPolygon, outerPolygon) {
        // Проверяем, находится ли innerPolygon внутри outerPolygon
        // Для простоты проверяем несколько точек внутреннего полигона
        const innerCoords = innerPolygon.boundary.coordinates[0];
        const outerCoords = outerPolygon.boundary.coordinates[0];
        
        // Проверяем несколько точек внутреннего полигона
        const testPoints = [
          innerCoords[0], // первая точка
          innerCoords[Math.floor(innerCoords.length / 2)], // средняя точка
          innerCoords[innerCoords.length - 2] // последняя точка (предпоследняя, т.к. последняя равна первой)
        ];
        
        for (const point of testPoints) {
          if (!isPointInPolygon(point, outerCoords)) {
            return false;
          }
        }
        
        return true;
      }
  
      function isPointInPolygon(point, polygon) {
        // Алгоритм ray casting для проверки нахождения точки в полигоне
        const [x, y] = point;
        let inside = false;
        
        for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
          const [xi, yi] = polygon[i];
          const [xj, yj] = polygon[j];
          
          const intersect = ((yi > y) !== (yj > y)) &&
            (x < (xj - xi) * (y - yi) / (yj - yi) + xi);
          
          if (intersect) inside = !inside;
        }
        
        return inside;
      }
  
      function filterMainDistricts(allDistricts) {
        // Сортируем районы по площади (от большего к меньшему)
        const districtsWithArea = allDistricts.map(district => {
          if (!district.boundary || district.boundary.type !== "Polygon") {
            return { ...district, area: 0 };
          }
          
          const area = calculatePolygonArea(district.boundary.coordinates);
          return { ...district, area };
        }).filter(d => d.area > 0); // Игнорируем районы без площади
        
        // Сортируем по убыванию площади
        districtsWithArea.sort((a, b) => b.area - a.area);
        
        const mainDistricts = [];
        
        for (let i = 0; i < districtsWithArea.length; i++) {
          const currentDistrict = districtsWithArea[i];
          let isContained = false;
          
          // Проверяем, не содержится ли текущий район в каком-либо уже добавленном большом районе
          for (let j = 0; j < mainDistricts.length; j++) {
            const mainDistrict = mainDistricts[j];
            
            // Если текущий район значительно меньше и находится внутри главного района
            if (currentDistrict.area < mainDistrict.area * 0.3 && 
                isPolygonInsidePolygon(currentDistrict, mainDistrict)) {
              isContained = true;
              break;
            }
          }
          
          // Если район не содержится в других главных районах, добавляем его
          if (!isContained) {
            mainDistricts.push(currentDistrict);
          }
        }
        
        console.log(`Отфильтровано: ${allDistricts.length} -> ${mainDistricts.length} главных районов`);
        return mainDistricts;
      }
  
      function createDistrictPolygon(district) {
        if (!district.boundary || !district.boundary.coordinates) {
          console.warn(`Пропускаем ${district.name} - нет координат`);
          return null;
        }
        const boundaryType = district.boundary.type;
        const coordinates = district.boundary.coordinates;
        if (boundaryType === "Point" || boundaryType === "LineString") {
          console.log(`Пропускаем ${district.name} - тип ${boundaryType}`);
          return null;
        }
        try {
          let latLngCoords;
          if (boundaryType === "Polygon") {
            latLngCoords = convertGeoJSONCoords(coordinates);
          } else if (boundaryType === "MultiPolygon") {
            latLngCoords = coordinates.map(polygon => polygon.map(ring => ring.map(coord => [coord[1], coord[0]])));
          } else {
            console.warn(`Пропускаем ${district.name} - неизвестный тип: ${boundaryType}`);
            return null;
          }
          const polygon = L.polygon(latLngCoords, {
            color: '#999',
            weight: 1,
            fillOpacity: 0,
            interactive: true
          });
          return polygon;
        } catch (error) {
          console.error(`Ошибка при создании полигона для ${district.name}:`, error);
          return null;
        }
      }
  
      function updateSelectedAreasList(highlighted) {
        const selectedDistrictsList = document.getElementById('selectedDistrictsList');
        if (!selectedDistrictsList) return; // if not present, don't try to update
        requestAnimationFrame(() => {
          selectedDistrictsList.innerHTML = '';
          if (!highlighted || highlighted.length === 0) {
            selectedDistrictsList.innerHTML = '<li class="empty-state">Пока ничего не выделено</li>';
          } else {
            highlighted.forEach(d => {
              const li = document.createElement('li');
              li.className = 'selected-district-item';
              li.innerHTML = `
                <span>${d.name}</span>
                <button class="remove-district-btn" data-name="${d.name}">×</button>
              `;
              selectedDistrictsList.appendChild(li);
            });
          }
        });
      }
  
      function highlightDistrict(layer, color = '#5b7cfa') {
        layer.setStyle({ color, fillColor: color, fillOpacity: 0.3, weight: 3, dashArray: null });
        layer.bringToFront();
      }
  
      function clearHighlights() {
        districtLayers.forEach(dl => {
          if (dl && dl.polygon) dl.polygon.setStyle({ color: '#999', weight: 1, fillOpacity: 0 });
        });
        highlightedDistricts = [];
        updateSelectedAreasList(highlightedDistricts);
        if (clearBtn) clearBtn.disabled = true;
        const acInput = document.getElementById('autocomplete');
        if (acInput) acInput.value = '';
        if (drawnRectangle) {
          map.removeLayer(drawnRectangle);
          drawnRectangle = null;
        }
      }
  
      function searchDistrict() {
        const input = document.getElementById('autocomplete');
        if (!input) return;
        const nameRaw = input.value.trim();
        if (!nameRaw) return;
        const normalizedQuery = nameRaw.toLowerCase().replace(/\s+/g, '-').replace(/[^\w-]/g, '');
  
        let match = districtLayers.find(dl => {
          if (!dl.data || !dl.data.name) return false;
          const normalizedName = dl.data.name.toLowerCase().replace(/\s+/g, '-').replace(/[^\w-]/g, '');
          return normalizedName === normalizedQuery || normalizedName.includes(normalizedQuery) || normalizedQuery.includes(normalizedName);
        });
  
        if (match) {
          clearHighlights();
          highlightDistrict(match.polygon);
          map.fitBounds(match.polygon.getBounds(), { padding: [50, 50] });
          highlightedDistricts = [match.data];
          updateSelectedAreasList(highlightedDistricts);
          if (clearBtn) clearBtn.disabled = false;
          return;
        }
  
        const event = new CustomEvent('autoComplete_noResult', { detail: { query: nameRaw, results: [] } });
        document.dispatchEvent(event);
      }
  
      // Draw rectangle
      if (drawRectBtn) {
        drawRectBtn.addEventListener('click', () => {
          const drawControl = new L.Draw.Rectangle(map, {
            shapeOptions: { color: '#5b7cfa', weight: 3, fillOpacity: 0.1, dashArray: '5, 5' },
            guideLayersOptions: { color: '#5b7cfa', weight: 2, dashArray: '3, 3' }
          });
          drawControl.enable();
          map.once(L.Draw.Event.CREATED, e => {
            if (drawnRectangle) map.removeLayer(drawnRectangle);
            drawnRectangle = e.layer;
            drawnRectangle.addTo(map);
            const bounds = drawnRectangle.getBounds();
            highlightedDistricts = [];
            districtLayers.forEach(dl => {
              try {
                if (bounds.intersects(dl.polygon.getBounds())) {
                  highlightDistrict(dl.polygon);
                  highlightedDistricts.push(dl.data);
                }
              } catch (err) { /* ignore */ }
            });
            updateSelectedAreasList(highlightedDistricts);
            if (clearBtn) clearBtn.disabled = highlightedDistricts.length === 0;
          });
        });
      }
  
      if (clearBtn) {
        clearBtn.addEventListener('click', () => clearHighlights());
      }
  
      if (searchButton) searchButton.addEventListener('click', searchDistrict);
      const acInputEl = document.getElementById('autocomplete');
      if (acInputEl) {
        acInputEl.addEventListener('keypress', (e) => { if (e.key === 'Enter') searchDistrict(); });
      }
  
      const uaeBounds = L.latLngBounds(L.latLng(22.5, 51.5), L.latLng(26.5, 56.5));
      if (locateBtn) {
        locateBtn.addEventListener('click', () => {
          if (spinner) setDisplayIfExists(spinner, 'block');
          locateBtn.classList.add('loading');
  
          map.locate({ setView: false, maxZoom: 15, enableHighAccuracy: true, timeout: 10000 })
            .on('locationfound', e => {
              if (spinner) setDisplayIfExists(spinner, 'none');
              locateBtn.classList.remove('loading');
              const userLat = e.latlng.lat, userLng = e.latlng.lng;
              if (uaeBounds.contains(e.latlng)) {
                map.flyTo(e.latlng, 15, { animate: true, duration: 1 });
                L.circle(e.latlng, {
                  radius: e.accuracy / 2,
                  color: '#5b7cfa',
                  fillColor: '#4a67e8',
                  fillOpacity: 0.2
                }).addTo(map).bindPopup("Вы находитесь здесь (точность ±" + Math.round(e.accuracy) + " метров)").openPopup();
              } else {
                const center = map.getCenter();
                const popup = L.popup({ className: 'uae-alert-popup', closeButton: true })
                  .setLatLng(center)
                  .setContent(`<div class="uae-location-alert"><h3>Вы находитесь за пределами ОАЭ</h3><p>Сервис доступен только на территории Объединённых Арабских Эмиратов</p><p>Ваши координаты: ${userLat.toFixed(4)}, ${userLng.toFixed(4)}</p></div>`)
                  .openOn(map);
                popup.off('remove');
              }
            }).on('locationerror', e => {
              if (spinner) setDisplayIfExists(spinner, 'none');
              locateBtn.classList.remove('loading');
              alert("Не удалось определить ваше местоположение: " + e.message);
            });
        });
      }
  
      // Load districts.json
      if (spinner) setDisplayIfExists(spinner, 'block');
      fetch('/districts.json')
        .then(res => res.json())
        .then(data => {
          districts = data;
          
          // ФИЛЬТРАЦИЯ: Оставляем только главные районы
          const mainDistricts = filterMainDistricts(data);
          const names = mainDistricts.map(d => d.name);
  
          // Простой поиск без autocomplete.js
          const searchInput = document.getElementById('autocomplete');
          if (searchInput) {
            // Создаем datalist для автодополнения
            const datalist = document.createElement('datalist');
            datalist.id = 'districts-datalist';
            
            // Добавляем опции для всех районов
            names.forEach(name => {
              const option = document.createElement('option');
              option.value = name;
              datalist.appendChild(option);
            });
            
            // Добавляем datalist в DOM
            document.body.appendChild(datalist);
            
            // Привязываем datalist к input
            searchInput.setAttribute('list', 'districts-datalist');
            
            // Обработчик выбора из списка
            searchInput.addEventListener('change', function() {
              const selectedName = this.value;
              const match = districtLayers.find(dl => dl.data.name === selectedName);
              if (match) {
                clearHighlights();
                highlightDistrict(match.polygon);
                map.fitBounds(match.polygon.getBounds(), { padding: [50, 50] });
                highlightedDistricts = [match.data];
                updateSelectedAreasList(highlightedDistricts);
                if (clearBtn) clearBtn.disabled = false;
              }
            });
          }
  
          // Filter valid polygons from main districts
          const validDistricts = mainDistricts.filter(d => d.boundary && (d.boundary.type === "Polygon" || d.boundary.type === "MultiPolygon"));
          console.log(`Загружено ${data.length} районов, отфильтровано до ${validDistricts.length} главных районов`);
  
          validDistricts.forEach((d, index) => {
            setTimeout(() => {
              const polygon = createDistrictPolygon(d);
              if (polygon) {
                polygon.addTo(map);
                const safeUrlName = String(d.name).toLowerCase().replace(/\s+/g, '-').replace(/[^\w-]/g, '');
                polygon.bindPopup(`
                  <div style="font-weight: 600; margin-bottom: 5px;">${d.name}</div>
                  <div style="display: flex; gap: 5px; margin-top: 10px;">
                    <button style="
                      background: linear-gradient(135deg, var(--primary), var(--secondary));
                      color: white; 
                      border: none;
                      padding: 5px 10px;
                      border-radius: 12px;
                      cursor: pointer;
                      flex: 1;
                      transition: var(--transition-fast);
                    " onclick="window.location.href = '/district/${safeUrlName}'">
                      Подробнее
                    </button>
                  </div>
                `);
  
                polygon.on('click', () => {
                  clearHighlights();
                  highlightDistrict(polygon);
                  map.fitBounds(polygon.getBounds(), { padding: [50, 50] });
                  highlightedDistricts = [d];
                  updateSelectedAreasList(highlightedDistricts);
                  if (clearBtn) clearBtn.disabled = false;
                  const acEl = document.querySelector("#autocomplete");
                  if (acEl) acEl.value = '';
                });
  
                districtLayers.push({ polygon, data: d });
              }
            }, index * 5);
          });
  
          if (spinner) setDisplayIfExists(spinner, 'none');
        })
        .catch(error => {
          console.error("Ошибка загрузки данных районов:", error);
          const selectedDistrictsList = document.getElementById('selectedDistrictsList');
          if (selectedDistrictsList) {
            selectedDistrictsList.innerHTML = `<li class="empty-state" style="color: #ef4444;"><i class="fas fa-exclamation-circle"></i> Ошибка загрузки данных: ${error.message}</li>`;
          }
          if (spinner) setDisplayIfExists(spinner, 'none');
        });
  
      // Remove district from highlighted set (delegated)
      document.addEventListener('click', function(e) {
        if (e.target.classList.contains('remove-district-btn')) {
          const districtName = e.target.getAttribute('data-name');
          const districtIndex = highlightedDistricts.findIndex(d => d.name === districtName);
          if (districtIndex !== -1) {
            const layer = districtLayers.find(dl => dl.data.name === districtName);
            if (layer) layer.polygon.setStyle({ color: '#999', weight: 1, fillOpacity: 0 });
            highlightedDistricts.splice(districtIndex, 1);
            updateSelectedAreasList(highlightedDistricts);
            if (highlightedDistricts.length === 0) {
              if (clearBtn) clearBtn.disabled = true;
              if (drawnRectangle) { map.removeLayer(drawnRectangle); drawnRectangle = null; }
            }
          }
        }
      });
      
    })(); // end mapModule
  } // end if map exists
  
  /* =========================
        DISTRICT PAGE LOADER
        ========================= */
  (function districtPageLoader() {
    console.log('=== DISTRICT PAGE LOADER INITIALIZED ===');
    
    document.addEventListener('DOMContentLoaded', function() {
      const path = decodeURIComponent(window.location.pathname || '');
      console.log('Current path:', path);
      
      if (path.startsWith('/district/')) {
        let districtName = path.replace('/district/', '').trim();
        districtName = districtName.replace(/\s+/g, '-').replace(/[^\w-]/g, '');
        console.log('Loading district page for:', districtName);
        
        // Скрываем основную страницу
        const container = document.querySelector('.container');
        if (container) {
          console.log('Hiding main container');
          container.style.display = 'none';
        }

        // Скрываем футер на странице района
        const footer = document.querySelector('.footer');
        if (footer) {
          console.log('Hiding footer on district page');
          footer.style.display = 'none';
        }

        // Показываем страницу района
        const districtPage = document.getElementById('districtPage');
        if (districtPage) {
          console.log('Showing district page');
          districtPage.style.display = 'block';
          
          // Убираем overflow: hidden с body для возможности прокрутки
          document.body.style.overflow = 'auto';
          document.body.style.height = 'auto';
          document.documentElement.style.overflow = 'auto';
          document.documentElement.style.height = 'auto';
        }
        
        if (districtName) {
          fetch(`/districts/${districtName}.json`)
            .then(response => {
              if (!response.ok) throw new Error('not found');
              return response.json();
            })
            .then(data => {
              console.log('District data loaded:', data);
              renderDistrict(data);
            })
            .catch((error) => {
              console.error('Error loading district:', error);
              showNotFound();
            });
        } else {
          showNotFound();
        }
      }
    });

    function renderDistrict(data) {
      console.log('Rendering district:', data.name);
      const container = document.getElementById('districtContent');
      if (!container) {
        console.error('District content container not found');
        return;
      }
      
      // Очищаем контейнер
      container.innerHTML = '';
    
      
      // Заголовок района
      const title = document.createElement('h1');
      title.className = 'district-title';
      title.textContent = data.name;
      title.style.cssText = `
        font-size: 2.5em;
        margin-bottom: 30px;
        background: linear-gradient(90deg, var(--primary), var(--secondary));
        -webkit-background-clip: text;
        background-clip: text;
        color: transparent;
      `;
      container.appendChild(title);
      
      // Остальной контент
      (data.sections || []).forEach(section => {
        let sectionHTML = `<div class="info-section" style="margin-bottom: 40px;">
          <h2 style="font-size: 1.5em; color: var(--primary); margin-bottom: 20px; padding-bottom: 10px; border-bottom: 2px solid var(--border); display: flex; align-items: center; gap: 10px;">
            <i class="${section.icon}"></i> ${section.title}
          </h2>
          ${section.description ? `<p style="font-size: 1.1em; line-height: 1.6; margin-bottom: 20px; color: var(--muted);">${section.description}</p>` : ''}`;
        
        if (section.type === "list") {
          sectionHTML += `<ul style="columns: 2; column-gap: 30px; padding-left: 20px;">${ section.items.map(item => `<li style="margin-bottom: 8px; line-height: 1.6;">${item}</li>`).join('') }</ul>`;
        } else if (section.type === "gallery") {
          sectionHTML += `<div class="image-gallery" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 20px; margin-top: 20px;">
            ${ section.items.map(photo => `
              <div class="gallery-item" onclick="openModal('/${photo}')" style="border-radius: 14px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.1); cursor: pointer; transition: transform 0.3s;">
                <div class="gallery-item-img-container" style="position: relative;">
                  <div class="gallery-item-blur-bg" style="position: absolute; top: 0; left: 0; right: 0; bottom: 0; background-image: url('/${photo}'); background-size: cover; filter: blur(10px); opacity: 0; transition: opacity 0.3s;"></div>
                  <img src="/${photo}" alt="${data.name}" style="width: 100%; height: 200px; object-fit: cover; position: relative; z-index: 1;" onload="this.parentNode.querySelector('.gallery-item-blur-bg').style.opacity='1'">
                </div>
              </div>
            `).join('') }
          </div>`;
        } else if (section.items && Array.isArray(section.items)) {
          sectionHTML += `<div class="info-grid" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin-top: 20px;">
            ${ section.items.map(item => `
              <div class="info-card" style="background: var(--surface-2); padding: 25px; border-radius: 14px; border: 1px solid var(--border); transition: transform 0.3s, box-shadow 0.3s;">
                <h4 style="font-size: 1.2em; margin-bottom: 10px; color: var(--primary); display: flex; align-items: center; gap: 8px;">
                  ${item.icon ? `<i class="${item.icon}"></i>` : ''} ${item.label}
                </h4>
                <p style="font-size: 1.1em; line-height: 1.5; color: var(--text);">${item.value}</p>
              </div>
            `).join('') }
          </div>`;
        }
        sectionHTML += `</div>`;
        container.innerHTML += sectionHTML;
      });
      
      const notFoundEl = document.getElementById('districtNotFound');
      if (notFoundEl) notFoundEl.style.display = 'none';
      
      console.log('District page rendered successfully');
    }

    function showNotFound() {
      console.log('Showing not found message');
      const container = document.getElementById('districtContent');
      if (container) container.innerHTML = '';
      const notFoundEl = document.getElementById('districtNotFound');
      if (notFoundEl) {
        notFoundEl.style.display = 'block';
      }
    }

    // Модальное окно для изображений
    window.openModal = function(src) {
      const modal = document.getElementById('imageModal');
      const modalImg = document.getElementById('modalImage');
      if (!modal || !modalImg) return;
      modal.style.display = 'block';
      modalImg.src = src;
    };

    window.closeModal = function() {
      const modal = document.getElementById('imageModal');
      if (!modal) return;
      modal.style.display = 'none';
    };
  })();
  
})(); // end globalScope