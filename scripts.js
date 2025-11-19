  /* ===========================
    Unified scripts for index.html and analyst.html
    - All behaviors are guarded: code runs only if relevant DOM nodes exist.
    - Theme init is idempotent (works on both pages).
    - Map-related logic executes only when #map exists.
    - Analyst page logic executes only when its elements exist.
    =========================== */

    (function globalScope() {
      'use strict';
    
      /* =========================
      GLOBAL THEME MANAGEMENT
      Applies to all pages and persists between pages
      ========================= */
      (function globalThemeManager() {
        console.log('=== GLOBAL THEME MANAGER INITIALIZED ===');
        const root = document.documentElement;
        
        // Function to apply theme
        function applyTheme(theme) {
          console.log('Applying theme:', theme);
          root.setAttribute('data-theme', theme);
          try {
            localStorage.setItem('theme', theme);
          } catch (e) {
            console.warn('Failed to save theme to localStorage:', e);
          }
        }
        
        // Initialize theme - DARK by default
        function initTheme() {
          let savedTheme = 'dark'; // Всегда темная по умолчанию
          
          try {
            // Проверяем есть ли сохраненная тема
            const stored = localStorage.getItem('theme');
            if (stored === 'light' || stored === 'dark') {
              savedTheme = stored;
            }
          } catch (e) {
            console.warn('Failed to load theme from localStorage:', e);
          }
          
          // Применяем тему немедленно
          applyTheme(savedTheme);
          console.log('Theme initialized:', savedTheme);
        }
        
        // Set up theme toggle button (only on main page)
        function initThemeToggle() {
          const themeToggle = document.getElementById('theme-toggle');
          
          if (themeToggle) {
            console.log('Theme toggle button found on main page');
            
            themeToggle.addEventListener('click', function() {
              const currentTheme = root.getAttribute('data-theme') || 'dark';
              const newTheme = currentTheme === 'light' ? 'dark' : 'light';
              
              console.log('Toggling theme from', currentTheme, 'to', newTheme);
              applyTheme(newTheme);
            });
          }
        }
        
        // Listen for theme changes in other tabs
        function setupCrossTabSync() {
          window.addEventListener('storage', function(e) {
            if (e.key === 'theme') {
              console.log('Theme changed in another tab:', e.newValue);
              applyTheme(e.newValue);
            }
          });
        }
        
        // Initialize everything
        function init() {
          initTheme();
          initThemeToggle();
          setupCrossTabSync();
        }
        
        // Start immediately
        init();
        // Force theme check on page load
        window.addEventListener('load', function() {
          setTimeout(() => {
            const savedTheme = localStorage.getItem('theme') || 'dark';
            const currentTheme = root.getAttribute('data-theme');
            
            if (currentTheme !== savedTheme) {
              console.log('Correcting theme mismatch:', { current: currentTheme, saved: savedTheme });
              applyTheme(savedTheme);
            }
          }, 100);
        });
      })();
      
      /* =========================
      FLOATING PARTICLES - for all pages
      ========================= */
      (function initParticles() {
        console.log('=== FLOATING PARTICLES INITIALIZED ===');
        
        function createParticles() {
          const container = document.getElementById('particles-container');
          if (!container) {
            console.log('No particles container found on this page');
            return;
          }
          
          // УДАЛЯЕМ старые частицы перед созданием новых
          container.innerHTML = '';
          
          const particleCount = 35;
          const isDarkTheme = document.documentElement.getAttribute('data-theme') === 'dark';
          
          for (let i = 0; i < particleCount; i++) {
            const particle = document.createElement('div');
            particle.classList.add('particle');
            
            // Случайные свойства
            const size = Math.random() * 6 + 3;
            const posX = Math.random() * 100;
            const posY = Math.random() * 100;
            const delay = Math.random() * 20;
            const duration = Math.random() * 15 + 15;
            
            let color;
            
            if (isDarkTheme) {
              const colors = [
                'rgba(167, 139, 250, 0.7)', // Светло-фиолетовый
                'rgba(139, 92, 246, 0.7)',  // Основной фиолетовый
                'rgba(124, 58, 237, 0.7)',  // Насыщенный фиолетовый
                'rgba(192, 132, 252, 0.7)', // Лавандовый
                'rgba(147, 51, 234, 0.7)'   // Темный фиолетовый
              ];
              color = colors[Math.floor(Math.random() * colors.length)];
            } else {
              const colors = [
                'rgba(79, 70, 229, 0.8)',   // Индиго
                'rgba(67, 56, 202, 0.8)',   // Темный индиго
                'rgba(109, 40, 217, 0.8)',  // Фиолетовый
                'rgba(91, 33, 182, 0.8)',   // Темный фиолетовый
                'rgba(124, 58, 237, 0.8)'   // Яркий фиолетовый
              ];
              color = colors[Math.floor(Math.random() * colors.length)];
            }
            
            particle.style.width = `${size}px`;
            particle.style.height = `${size}px`;
            particle.style.left = `${posX}%`;
            particle.style.top = `${posY}%`;
            particle.style.background = color;
            particle.style.animationDelay = `${delay}s`;
            particle.style.animationDuration = `${duration}s`;
            particle.style.boxShadow = `0 0 10px ${color}`;
            
            container.appendChild(particle);
          }
          
          console.log(`Created ${particleCount} particles for ${isDarkTheme ? 'dark' : 'light'} theme`);
        }
        
        // Создаем частицы когда DOM загружен
        document.addEventListener('DOMContentLoaded', function() {
          createParticles();
        });
        // Обновляем частицы при смене темы
        const observer = new MutationObserver(function(mutations) {
          mutations.forEach(function(mutation) {
            if (mutation.attributeName === 'data-theme') {
              console.log('Theme changed, updating particles...');
              // Удаляем старые частицы
              const container = document.getElementById('particles-container');
              if (container) {
                container.innerHTML = '';
                // Создаем новые частицы с правильными цветами
                createParticles();
              }
            }
          });
        });
        
        observer.observe(document.documentElement, {
          attributes: true,
          attributeFilter: ['data-theme']
        });
      })();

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
      
              // Initialize autocomplete only if autoComplete library is present
              try {
                if (window.autoComplete) {
                  autoCompleteJS = new autoComplete({
                    selector: "#autocomplete",
                    placeHolder: "Поиск района...",
                    data: { src: names, cache: true, filter: (list) => list.sort() },
                    threshold: 1,
                    searchEngine: "strict",
                    resultsList: {
                      element: (list, data) => {
                        if (!data.results.length) {
                          const message = document.createElement("div");
                          message.setAttribute("class", "no_result");
                          message.innerHTML = `<span>Не найдено результатов для "${data.query}"</span>`;
                          list.appendChild(message);
                        }
                      },
                      noResults: true,
                      maxResults: 15,
                      tabSelect: true
                    },
                    resultItem: {
                      element: (item, data) => {
                        item.innerHTML = data.value.replace(new RegExp(data.query, "gi"), match => `<b>${match}</b>`);
                      },
                      highlight: { render: true }
                    },
                    events: {
                      input: {
                        focus: () => { if (autoCompleteJS.input.value.length) autoCompleteJS.start(); },
                        selection: event => {
                          const name = event.detail.selection.value;
                          document.querySelector("#autocomplete").value = name;
                          const match = districtLayers.find(dl => dl.data.name === name);
                          if (match) {
                            clearHighlights();
                            highlightDistrict(match.polygon);
                            map.fitBounds(match.polygon.getBounds(), { padding: [50, 50] });
                            highlightedDistricts = [match.data];
                            updateSelectedAreasList(highlightedDistricts);
                            if (clearBtn) clearBtn.disabled = false;
                          }
                        }
                      }
                    }
                  });
      
                  map.on('click', () => { try { autoCompleteJS.close(); } catch (e) {} });
                }
              } catch (err) {
                console.warn('autoComplete init failed', err);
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
      
          // District page loader (if path /district/...)
          document.addEventListener('DOMContentLoaded', function() {
            const path = decodeURIComponent(window.location.pathname || '');
            if (path.startsWith('/district/')) {
              let districtName = path.replace('/district/', '').trim();
              districtName = districtName.replace(/\s+/g, '-').replace(/[^\w-]/g, '');
              if (districtName) {
                fetch(`/districts/${districtName}.json`)
                  .then(response => {
                    if (!response.ok) throw new Error('not found');
                    return response.json();
                  })
                  .then(data => renderDistrict(data))
                  .catch(() => showNotFound());
              } else {
                showNotFound();
              }
      
              const header = document.querySelector('.header');
              if (header) header.style.display = 'none';
              const appEl = document.getElementById('app');
              if (appEl) appEl.style.display = 'none';
              const proj = document.querySelector('.project-info');
              if (proj) proj.style.display = 'none';
              const districtPage = document.getElementById('districtPage');
              if (districtPage) districtPage.style.display = 'block';
            }
          });
      
          function renderDistrict(data) {
            const container = document.getElementById('districtContent');
            if (!container) return;
            container.innerHTML = `<h1 class="district-title">${data.name}</h1>`;
            (data.sections || []).forEach(section => {
              let sectionHTML = `<div class="info-section"><h2><i class="${section.icon}"></i> ${section.title}</h2>${section.description ? `<p>${section.description}</p>` : ''}`;
              if (section.type === "list") {
                sectionHTML += `<ul style="columns:2; column-gap:30px;">${ section.items.map(item => `<li>${item}</li>`).join('') }</ul>`;
              } else if (section.type === "gallery") {
                sectionHTML += `<div class="image-gallery">${ section.items.map(photo => `
                  <div class="gallery-item" onclick="openModal('/${photo}')">
                    <div class="gallery-item-img-container">
                      <div class="gallery-item-blur-bg" style="background-image:url('/${photo}')"></div>
                      <img src="/${photo}" alt="${data.name}" onload="this.parentNode.querySelector('.gallery-item-blur-bg').style.opacity='1'">
                    </div>
                  </div>
                `).join('') }</div>`;
              } else if (section.items && Array.isArray(section.items)) {
                sectionHTML += `<div class="info-grid">${ section.items.map(item => `
                  <div class="info-card">
                    <h4>${item.icon ? `<i class="${item.icon}"></i>` : ''} ${item.label}</h4>
                    <p>${item.value}</p>
                  </div>
                `).join('') }</div>`;
              }
              sectionHTML += `</div>`;
              container.innerHTML += sectionHTML;
            });
            const notFoundEl = document.getElementById('districtNotFound');
            if (notFoundEl) notFoundEl.style.display = 'none';
          }
      
          function showNotFound() {
            const container = document.getElementById('districtContent');
            if (container) container.innerHTML = '';
            const notFoundEl = document.getElementById('districtNotFound');
            if (notFoundEl) notFoundEl.style.display = 'block';
          }
      
          // Modal helpers used by rendered district gallery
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
      
        })(); // end mapModule
      } // end if map exists
    
    
      /* =========================
          ANALYST PAGE
          Execute only if analyst page elements exist
          ========================= */
      if (document.getElementById('analyze-btn') || document.getElementById('generate-chart-btn')) {
        (function analystModule(){
          function parseUrlParams() {
            const urlParams = new URLSearchParams(window.location.search);
            const district = urlParams.get('district');
            const startDate = urlParams.get('start_date');
            const endDate = urlParams.get('end_date');
            
            return { district, startDate, endDate };
          }
          
          // Функция для автоматической загрузки аналитики при наличии параметров
          function autoLoadAnalyticsFromParams() {
            const params = parseUrlParams();
            
            if (params.district) {
              console.log('Auto-loading analytics for district:', params.district);
              
              // Заполняем поле района
              const districtInput = document.getElementById('district-input');
              if (districtInput) {
                districtInput.value = params.district;
                selectedDistrict = params.district;
                console.log('District set to:', params.district);
              }
              
              // Заполняем даты если они есть
              if (params.startDate && params.endDate) {
                const startDateInput = document.getElementById('start-date');
                const endDateInput = document.getElementById('end-date');
                
                if (startDateInput && endDateInput) {
                  startDateInput.value = params.startDate;
                  endDateInput.value = params.endDate;
                  
                  // Обновляем Flatpickr если он инициализирован
                  try {
                    if (window.flatpickr) {
                      const startPicker = startDateInput._flatpickr;
                      const endPicker = endDateInput._flatpickr;
                      if (startPicker) startPicker.setDate(params.startDate);
                      if (endPicker) endPicker.setDate(params.endDate);
                    }
                  } catch (e) {
                    console.warn('Flatpickr update error:', e);
                  }
                  
                  console.log('Dates set to:', params.startDate, params.endDate);
                  
                  // Автоматически запускаем анализ с задержкой
                  setTimeout(() => {
                    console.log('Auto-triggering analysis...');
                    if (typeof onAnalyze === 'function') {
                      onAnalyze();
                    }
                  }, 1500);
                }
              }
            }
          }

          // Scroll to top control
          (function scrollTopInit(){
            const btn = document.getElementById('scrollTopBtn');
            if (!btn) return;
            const onScroll = () => { btn.style.display = window.scrollY > 300 ? 'inline-flex' : 'none'; };
            window.addEventListener('scroll', onScroll, { passive: true });
            btn.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));
          })();
          
    

          // Flatpickr (if available)
          try {
            if (window.flatpickr) {
              flatpickr('#start-date', { dateFormat: 'Y-m-d', locale: 'ru', maxDate: new Date() });
              flatpickr('#end-date', { dateFormat: 'Y-m-d', locale: 'ru', maxDate: new Date() });
            }
          } catch (e) { console.warn('flatpickr init failed', e); }
    
          // State
          let currentData = null; let currentTab = 'current'; let currentPage = 1; const perPage = 25; let selectedDistrict = '';
          const districtsCache = new Map();
    
          // District autocomplete for analyst page
          const districtInput = document.getElementById('district-input');
          const districtSuggestions = document.getElementById('district-suggestions');
    
          if (districtInput) {
            districtInput.addEventListener('input', async function() {
              const query = this.value.trim();
              if (query.length < 1) { if (districtSuggestions) districtSuggestions.style.display = 'none'; return; }
              if (districtsCache.has(query)) { displayDistricts(districtsCache.get(query), query); return; }
              try {
                const response = await fetch(`/api/districts?query=${encodeURIComponent(query)}&limit=0`);
                if (!response.ok) throw new Error('Ошибка при загрузке районов');
                const districts = await response.json();
                districtsCache.set(query, districts);
                displayDistricts(districts, query);
              } catch (error) {
                console.error('Ошибка при поиске районов:', error);
                if (districtSuggestions) {
                  districtSuggestions.innerHTML = '<div class="district-suggestion" style="color:#e74c3c">Ошибка загрузки. Попробуйте еще раз.</div>';
                  districtSuggestions.style.display = 'block';
                }
              }
            });
          }
    
          function displayDistricts(districts, query) {
            if (!districtSuggestions) return;
            if ((districts?.length || 0) === 0) { districtSuggestions.style.display = 'none'; return; }
            districtSuggestions.innerHTML = '';
            const limited = districts.slice(0, 100);
            const queryLower = (query||'').toLowerCase();
            limited.forEach(district => {
              const suggestion = document.createElement('div');
              suggestion.className = 'district-suggestion';
              const districtLower = district.toLowerCase();
              const idx = districtLower.indexOf(queryLower);
              if (idx !== -1) {
                const before = district.substring(0, idx);
                const match = district.substring(idx, idx + query.length);
                const after = district.substring(idx + query.length);
                suggestion.innerHTML = `${before}<strong>${match}</strong>${after}`;
              } else {
                let temp = district;
                queryLower.split(/\s+/).forEach(w => {
                  if (w.length > 2) {
                    const pos = temp.toLowerCase().indexOf(w);
                    if (pos !== -1) temp = `${temp.substring(0,pos)}<strong>${temp.substring(pos, pos+w.length)}</strong>${temp.substring(pos+w.length)}`;
                  }
                });
                suggestion.innerHTML = temp;
              }
              suggestion.addEventListener('click', () => {
                districtInput.value = district; selectedDistrict = district; districtSuggestions.style.display = 'none';
              });
              districtSuggestions.appendChild(suggestion);
            });
            if (districts.length > 100) {
              const more = document.createElement('div');
              more.className = 'district-suggestion';
              more.style.cssText = 'font-style:italic;color:#666;';
              more.textContent = `… и еще ${districts.length - 100} районов`;
              districtSuggestions.appendChild(more);
            }
            districtSuggestions.style.display = 'block';
          }
    
          document.addEventListener('click', (e) => {
            if (districtInput && districtSuggestions) {
              if (!districtInput.contains(e.target) && !districtSuggestions.contains(e.target)) {
                districtSuggestions.style.display = 'none';
              }
            }
          });
    
          // Tabs
          document.querySelectorAll('.tab').forEach(tab => {
            tab.addEventListener('click', () => {
              document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
              document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
              tab.classList.add('active'); currentTab = tab.dataset.tab;
              const content = document.getElementById(`${currentTab}-content`);
              if (content) content.classList.add('active');
              if (currentData) updateTabContent();
            });
          });
    
          /* Chart functionality */
          /* Chart functionality */
          let priceChart = null;
          let fpChartStart = null;
          let fpChartEnd = null; // store flatpickr instances for chart date inputs
    
          function initChartDates() {
            if (!window.flatpickr) return;
            const endDate = new Date();
            const startDate = new Date();
            startDate.setDate(endDate.getDate() - 14);
    
            // save instances so we can programmatically set dates later
            fpChartStart = flatpickr('#chart-start-date', { dateFormat: 'Y-m-d', locale: 'ru', maxDate: new Date(), defaultDate: startDate });
            fpChartEnd   = flatpickr('#chart-end-date',   { dateFormat: 'Y-m-d', locale: 'ru', maxDate: new Date(), defaultDate: endDate });
          }
    
          async function fetchChartData(startDate, endDate, district = null) {
            try {
              const body = { start_date: startDate, end_date: endDate };
              if (district && district.trim() !== '') {
                body.district = district;
              }
              const response = await fetch('/api/price-dynamics', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body)
              });
              if (!response.ok) {
                const error = await response.json().catch(() => ({}));
                throw new Error(error.detail || 'Ошибка при загрузке данных для графика');
              }
              return await response.json();
            } catch (error) { throw error; }
          }
    
          function createChart(chartData, district) {
            const canvas = document.getElementById('price-chart');
            if (!canvas || !window.Chart) return;
            const ctx = canvas.getContext('2d');
            if (priceChart) {
              priceChart.destroy();
              priceChart = null;
            }
          
            // безопасная фильтрация и подготовка данных
            const safeChartData = (chartData || []).filter(item => {
              const num = (typeof item.avg_price_change === 'number') ? item.avg_price_change : parseFloat(String(item.avg_price_change).replace(',', '.'));
              if (isNaN(num)) return false;
              return Math.abs(num) <= 150;
            });
          
            const labels = safeChartData.map(item => {
              const date = new Date(item.date);
              return date.toLocaleDateString('ru-RU');
            });
            const data = safeChartData.map(item => item.avg_price_change);
          
            // ИСПРАВЛЕНИЕ: Правильно отображаем район в заголовке
            const titleText = district && district.trim() !== '' 
              ? `Динамика среднего изменения цен на недвижимость в районе ${district}`
              : 'Динамика среднего изменения цен на недвижимость в Дубае';
          
            console.log('📊 Строим график для района:', district, 'точек данных:', data.length);
          
            priceChart = new Chart(ctx, {
              type: 'line',
              data: {
                labels,
                datasets: [{
                  label: 'Среднее изменение цен (%)',
                  data,
                  borderColor: 'rgb(139, 92, 246)',
                  backgroundColor: 'rgba(139, 92, 246, 0.1)',
                  borderWidth: 3, fill: true, tension: 0.4,
                  pointBackgroundColor: 'rgb(139, 92, 246)', pointBorderColor: 'white', pointBorderWidth: 2, pointRadius: 5, pointHoverRadius: 7
                }]
              },
              options: {
                responsive: true, maintainAspectRatio: false,
                plugins: {
                  title: { display: true, text: titleText, font: { size: 16, weight: 'bold' } },
                  tooltip: { callbacks: { label: function(context) { return `Изменение: ${context.parsed.y > 0 ? '+' : ''}${context.parsed.y.toFixed(2)}%`; } } }
                },
                scales: {
                  y: {
                    beginAtZero: false,
                    title: { display: true, text: 'Изменение цен (%)' },
                    ticks: { callback: function(value) { return (value > 0 ? '+' : '') + value.toFixed(1) + '%'; } }
                  },
                  x: { title: { display: true, text: 'Дата' } }
                },
                interaction: { intersect: false, mode: 'index' }
              }
            });
          
            canvas.style.height = '400px';
          }
          
    
          // Unified chart builder used both by manual button and by analyze flow
          async function generateChartWithDates(startDate, endDate, district = null) {
            const chartLoading = document.getElementById('chart-loading');
            const chartContainer = document.getElementById('chart-container');
            const chartError = document.getElementById('chart-error-message');
          
            if (!startDate || !endDate) {
              showChartError('Пожалуйста, выберите обе даты для графика');
              return;
            }
            if (new Date(startDate) > new Date(endDate)) {
              showChartError('Дата начала не может быть позже даты окончания');
              return;
            }
          
            // ВАЖНОЕ ИСПРАВЛЕНИЕ: Получаем район из поля ввода если не передан явно
            if (!district) {
              const districtInput = document.getElementById('district-input');
              if (districtInput && districtInput.value.trim()) {
                district = districtInput.value.trim();
                console.log('📊 Using district from input:', district);
              }
            }
          
            if (fpChartStart && fpChartEnd) {
              try {
                // set visible datepickers to chosen dates (keeps UI consistent)
                fpChartStart.setDate(startDate, true);
                fpChartEnd.setDate(endDate, true);
              } catch (e) { /* ignore */ }
            }
          
            if (chartLoading) chartLoading.style.display = 'block';
            if (chartError) chartError.style.display = 'none';
            if (chartContainer) chartContainer.style.display = 'none';
          
            try {
              const chartData = await fetchChartData(startDate, endDate, district);
              if (chartData && chartData.length > 0) {
                createChart(chartData, district);
                if (chartContainer) chartContainer.style.display = 'block';
              } else {
                showChartError('Нет данных для построения графика в выбранном периоде');
              }
            } catch (error) {
              showChartError(error.message);
              console.error('Ошибка при построении графика:', error);
            } finally {
              if (chartLoading) chartLoading.style.display = 'none';
            }
          }
    
          // Generate chart button handler (reuse same function)
          const genChartBtn = document.getElementById('generate-chart-btn');
          if (genChartBtn) {
            genChartBtn.addEventListener('click', async function() {
              const startDate = (document.getElementById('chart-start-date') || {}).value;
              const endDate = (document.getElementById('chart-end-date') || {}).value;
              // pass null district here (manual button) — or set district if you want
              await generateChartWithDates(startDate, endDate, null);
            });
          }
    
          function showChartError(message) {
            const el = document.getElementById('chart-error-message');
            if (el) { el.textContent = message; el.style.display = 'block'; }
          }
    
          // Initialize chart dates if flatpickr present
          try { initChartDates(); } catch (e) { /* ignore */ }
          /* ============= Property Types Chart functionality ============= */
          /* ============= Property Types Chart functionality ============= */
          let propertyTypesChart = null;
    
          async function fetchPropertyTypesData(district, targetDate) {
            try {
              const response = await fetch('/api/property-types', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ district, target_date: targetDate })
              });
              if (!response.ok) {
                const error = await response.json().catch(() => ({}));
                throw new Error(error.detail || 'Ошибка при загрузке данных о типах недвижимости');
              }
              return await response.json();
            } catch (error) {
              throw error;
            }
          }
    
          function createPropertyTypesChart(data) {
            const canvas = document.getElementById('property-types-chart');
            if (!canvas || !window.Chart) return;
            const ctx = canvas.getContext('2d');
            
            // УНИЧТОЖАЕМ старую диаграмму если она существует
            if (propertyTypesChart) {
              propertyTypesChart.destroy();
              propertyTypesChart = null;
            }
            
            // Группируем данные: оставляем топ-3 типа + "Другие"
            const allTypes = [...data.distribution];
            
            // Если только один тип - показываем его без группировки
            if (allTypes.length === 1) {
              const singleType = allTypes[0];
              
              // Подготовка данных для Chart.js
              const labels = [singleType.type];
              const counts = [singleType.count];
              const percentages = [singleType.percentage];
              
              // Создаем диаграмму с одним типом
              createSingleTypeChart(ctx, labels, counts, percentages, data);
              return;
            }
            
            // Сортируем по количеству (по убыванию)
            allTypes.sort((a, b) => b.count - a.count);
            
            // Берем топ-3 типа, но не больше чем есть вообще
            const topTypes = allTypes.slice(0, Math.min(3, allTypes.length));

            // Все остальные объединяем в "Другие" только если они ЕСТЬ
            const otherTypes = allTypes.slice(Math.min(3, allTypes.length));
            const otherTotalCount = otherTypes.reduce((sum, item) => sum + item.count, 0);
            const otherTotalPercentage = otherTypes.reduce((sum, item) => sum + item.percentage, 0);

            // Создаем финальный массив данных
            const finalDistribution = [...topTypes];

            // Добавляем "Другие" только если есть реально другие типы (не пустой массив)
            if (otherTypes.length > 0 && otherTotalCount > 0) {
              finalDistribution.push({
                type: "Другие",
                count: otherTotalCount,
                percentage: otherTotalPercentage
              });
            }
            
            // Фильтруем нулевые значения
            const filteredDistribution = finalDistribution.filter(item => item.count > 0);
            
            // Подготовка данных для Chart.js
            const labels = filteredDistribution.map(item => item.type);
            const counts = filteredDistribution.map(item => item.count);
            const percentages = filteredDistribution.map(item => item.percentage);
            
            // Создаем диаграмму
            createDoughnutChart(ctx, labels, counts, percentages, data);
          }
          
          // Функция для создания диаграммы с одним типом
          function createSingleTypeChart(ctx, labels, counts, percentages, data) {
            // Функция для получения реальных цветов из CSS переменных
            function getCSSColor(variable) {
              const style = getComputedStyle(document.documentElement);
              return style.getPropertyValue(variable).trim();
            }

            const surfaceColor = getCSSColor('--surface') || '#ffffff';
            const primaryColor = getCSSColor('--primary') || '#8b5cf6';
            const textColor = getCSSColor('--text') || '#1e1b4b';
            const borderColor = getCSSColor('--border') || '#ddd6fe';

            // Цвета для секций диаграммы
            const backgroundColors = [
              primaryColor,
              getCSSColor('--secondary') || '#0ea5e9',
              getCSSColor('--accent') || '#06b6d4',
              getCSSColor('--success') || '#1db954',
              '#f59e0b'
            ];

            propertyTypesChart = new Chart(ctx, {
              type: 'doughnut',
              data: {
                labels: labels,
                datasets: [{
                  data: percentages,
                  backgroundColor: backgroundColors.slice(0, labels.length),
                  borderColor: surfaceColor,
                  borderWidth: 3,
                  hoverOffset: 15,
                  hoverBorderWidth: 4,
                  hoverBorderColor: primaryColor
                }]
              },
              options: {
                responsive: true,
                maintainAspectRatio: true,
                cutout: '55%',
                layout: {
                  padding: 20
                },
                plugins: {
                  legend: {
                    display: false
                  },
                  tooltip: {
                    backgroundColor: surfaceColor,
                    titleColor: textColor,
                    bodyColor: textColor,
                    borderColor: borderColor,
                    borderWidth: 1,
                    boxShadow: '0 10px 28px rgba(14, 165, 233, 0.12)',
                    padding: 12,
                    cornerRadius: 8,
                    callbacks: {
                      label: function(context) {
                        const label = context.label || '';
                        const value = context.parsed || 0;
                        const count = counts[context.dataIndex] || 0;
                        return `${label}: ${value}% (${count} объявлений)`;
                      },
                      title: function(tooltipItems) {
                        return 'Тип недвижимости';
                      }
                    }
                  }
                },
                animation: {
                  animateScale: true,
                  animateRotate: true,
                  duration: 800,
                  easing: 'easeOutQuart'
                },
                hover: {
                  mode: 'nearest',
                  intersect: true,
                  animationDuration: 300
                },
                elements: {
                  arc: {
                    borderWidth: 3,
                    hoverBorderWidth: 4,
                    hoverOffset: 12,
                    borderRadius: 3,
                    hoverBackgroundColor: function(context) {
                      const index = context.dataIndex;
                      const originalColor = backgroundColors[index % backgroundColors.length];
                      return lightenColor(originalColor, 15);
                    },
                    transitions: {
                      hoverOffset: {
                        animation: {
                          duration: 200,
                          easing: 'easeOutQuart'
                        }
                      },
                      hoverBorderWidth: {
                        animation: {
                          duration: 200,
                          easing: 'easeOutQuart'
                        }
                      },
                      backgroundColor: {
                        animation: {
                          duration: 200,
                          easing: 'easeOutQuart'
                        }
                      }
                    }
                  }
                },
                onClick: (evt, elements) => {
                  if (elements.length > 0) {
                    const index = elements[0].index;
                    const propertyType = labels[index];
                    const count = counts[index];
                    
                    const requestType = propertyType === "Другие" ? "Другие" : propertyType;
                    
                    console.log('Chart click:', { propertyType, requestType, count });
                    showPropertiesModal(requestType, data.district, data.target_date, count);
                  }
                }
              }
            });

            // Создаем кастомную легенду
            createCustomLegend([{
              type: labels[0],
              count: counts[0],
              percentage: percentages[0]
            }], data.target_date, data.used_file, data.district);
          }

          // Функция для создания стандартной круговой диаграммы
          function createDoughnutChart(ctx, labels, counts, percentages, data) {
            // Функция для получения реальных цветов из CSS переменных
            function getCSSColor(variable) {
              const style = getComputedStyle(document.documentElement);
              return style.getPropertyValue(variable).trim();
            }

            const surfaceColor = getCSSColor('--surface') || '#ffffff';
            const primaryColor = getCSSColor('--primary') || '#8b5cf6';
            const textColor = getCSSColor('--text') || '#1e1b4b';
            const borderColor = getCSSColor('--border') || '#ddd6fe';

            // Цвета для секций диаграммы
            const backgroundColors = [
              primaryColor,
              getCSSColor('--secondary') || '#0ea5e9',
              getCSSColor('--accent') || '#06b6d4',
              getCSSColor('--success') || '#1db954',
              '#f59e0b'
            ];

            propertyTypesChart = new Chart(ctx, {
              type: 'doughnut',
              data: {
                labels: labels,
                datasets: [{
                  data: percentages,
                  backgroundColor: backgroundColors.slice(0, labels.length),
                  borderColor: surfaceColor,
                  borderWidth: 3,
                  hoverOffset: 15,
                  hoverBorderWidth: 4,
                  hoverBorderColor: primaryColor
                }]
              },
              options: {
                responsive: true,
                maintainAspectRatio: true,
                cutout: '55%',
                layout: {
                  padding: 20
                },
                plugins: {
                  legend: {
                    display: false
                  },
                  tooltip: {
                    backgroundColor: surfaceColor,
                    titleColor: textColor,
                    bodyColor: textColor,
                    borderColor: borderColor,
                    borderWidth: 1,
                    boxShadow: '0 10px 28px rgba(14, 165, 233, 0.12)',
                    padding: 12,
                    cornerRadius: 8,
                    callbacks: {
                      label: function(context) {
                        const label = context.label || '';
                        const value = context.parsed || 0;
                        const count = counts[context.dataIndex] || 0;
                        return `${label}: ${value}% (${count} объявлений)`;
                      },
                      title: function(tooltipItems) {
                        return 'Тип недвижимости';
                      }
                    }
                  }
                },
                animation: {
                  animateScale: true,
                  animateRotate: true,
                  duration: 800,
                  easing: 'easeOutQuart'
                },
                hover: {
                  mode: 'nearest',
                  intersect: true,
                  animationDuration: 300
                },
                elements: {
                  arc: {
                    borderWidth: 3,
                    hoverBorderWidth: 4,
                    hoverOffset: 12,
                    borderRadius: 3,
                    hoverBackgroundColor: function(context) {
                      const index = context.dataIndex;
                      const originalColor = backgroundColors[index % backgroundColors.length];
                      return lightenColor(originalColor, 15);
                    },
                    transitions: {
                      hoverOffset: {
                        animation: {
                          duration: 200,
                          easing: 'easeOutQuart'
                        }
                      },
                      hoverBorderWidth: {
                        animation: {
                          duration: 200,
                          easing: 'easeOutQuart'
                        }
                      },
                      backgroundColor: {
                        animation: {
                          duration: 200,
                          easing: 'easeOutQuart'
                        }
                      }
                    }
                  }
                },
                onClick: (evt, elements) => {
                  if (elements.length > 0) {
                    const index = elements[0].index;
                    const propertyType = labels[index];
                    const count = counts[index];
                    
                    const requestType = propertyType === "Другие" ? "Другие" : propertyType;
                    
                    console.log('Chart click:', { propertyType, requestType, count });
                    showPropertiesModal(requestType, data.district, data.target_date, count);
                  }
                }
              }
            });

            // Создаем кастомную легенду
            createCustomLegend(labels.map((label, index) => ({
              type: label,
              count: counts[index],
              percentage: percentages[index]
            })), data.target_date, data.used_file, data.district);
          }

          // Вспомогательная функция для осветления цвета
          function lightenColor(color, percent) {
            // Простая реализация для hex цветов
            if (color.startsWith('#')) {
              const num = parseInt(color.slice(1), 16);
              const amt = Math.round(2.55 * percent);
              const R = (num >> 16) + amt;
              const G = (num >> 8 & 0x00FF) + amt;
              const B = (num & 0x0000FF) + amt;
              return "#" + (
                0x1000000 +
                (R < 255 ? R < 1 ? 0 : R : 255) * 0x10000 +
                (G < 255 ? G < 1 ? 0 : G : 255) * 0x100 +
                (B < 255 ? B < 1 ? 0 : B : 255)
              ).toString(16).slice(1);
            }
            return color; // Для CSS переменных возвращаем как есть
          }
          
          // Новая функция для показа модального окна
          async function showPropertiesModal(propertyType, district, targetDate, count) {
            console.log('=== OPENING MODAL ===');
            console.log('Parameters:', { propertyType, district, targetDate, count });
            const modal = document.getElementById('property-modal');
            const modalTitle = document.getElementById('modal-title');
            const modalContent = document.getElementById('modal-content');
            const modalLoading = document.getElementById('modal-loading');
            const closeModal = document.getElementById('close-modal');
          
            // Устанавливаем заголовок
            if (propertyType === "Другие") {
              modalTitle.textContent = `Разные типы недвижимости в ${district} (${count} объявлений)`;
            } else {
              modalTitle.textContent = `${propertyType} в ${district} (${count} объявлений)`;
            }
          
            // Показываем загрузку
            modalLoading.style.display = 'block';
            modalContent.innerHTML = '';
            
            // Важно: используем display: flex для центрирования
            modal.style.display = 'flex';
          
            try {
              console.log('Fetching properties...');
              // Для категории "Другие" нужно загружать все типы кроме основных
              const typesToFetch = propertyType === "Другие" ? "others" : propertyType;
              
              const properties = await fetchPropertiesByType(typesToFetch, district, targetDate);
              console.log('Received properties:', properties);
              console.log('Properties length:', properties.length);
              // Скрываем загрузку
              modalLoading.style.display = 'none';
          
              if (properties && properties.length > 0) {
                console.log('Rendering properties...');
                let contentHTML = `<div style="margin-bottom: 16px; color: var(--muted); font-size: 14px;">
                  Найдено ${properties.length} объявлений ${propertyType === "Другие" ? "в категории 'Другие'" : `типа "${propertyType}"`}
                </div>`;
          
                properties.forEach(property => {
                  // Для категории "Другие" показываем оригинальный тип, для остальных - выбранный тип
                  const displayType = propertyType === "Другие" ? (property.original_type || 'Неизвестно') : propertyType;
                  
                  contentHTML += `
                    <div class="modal-property-item">
                      <h4>${property.title || 'Без названия'}</h4>
                      <div class="modal-property-meta">
                        ${property.price ? `<span class="modal-property-chip"><strong>Цена:</strong> ${property.price}</span>` : ''}
                        <span class="modal-property-chip"><strong>Тип:</strong> ${displayType}</span>
                        ${property.area ? `<span class="modal-property-chip"><strong>Площадь:</strong> ${property.area}</span>` : ''}
                        ${property.bedrooms ? `<span class="modal-property-chip"><strong>Спальни:</strong> ${property.bedrooms}</span>` : ''}
                        ${property.bathrooms ? `<span class="modal-property-chip"><strong>Ванные:</strong> ${property.bathrooms}</span>` : ''}
                      </div>
                      ${property.location ? `<div style="margin-bottom: 8px; font-size: 13px; color: var(--muted);"><strong>Район:</strong> ${property.location}</div>` : ''}
                      ${property.url && property.url !== '#' ? `<a href="${property.url}" target="_blank" class="modal-property-link">Ссылка на объявление</a>` : ''}
                    </div>
                  `;
                });
          
                modalContent.innerHTML = contentHTML;
              } else {
                console.log('No properties found, showing empty message');
                modalContent.innerHTML = `
                  <div class="modal-empty">
                    <p>Не найдено объявлений ${propertyType === "Другие" ? "в категории 'Другие'" : `типа "${propertyType}"`}</p>
                    <p style="font-size: 14px; margin-top: 10px;">Попробуйте выбрать другую дату или район</p>
                  </div>
                `;
              }
            } catch (error) {
              console.error('Error in modal:', error);
              modalLoading.style.display = 'none';
              console.error('Ошибка при загрузке объявлений:', error);
              
              let errorMessage = error.message;
              if (errorMessage.includes('Файл данных не найден')) {
                errorMessage = 'Данные за выбранную дату не найдены';
              } else if (errorMessage.includes('отсутствуют необходимые колонки')) {
                errorMessage = 'В данных отсутствует информация о типах недвижимости';
              }
              
              modalContent.innerHTML = `
                <div class="modal-empty" style="color: var(--danger);">
                  <p>Ошибка при загрузке объявлений</p>
                  <p style="font-size: 14px; margin-top: 10px;">${errorMessage}</p>
                  <p style="font-size: 12px; margin-top: 8px; opacity: 0.7;">Тип: ${propertyType}, Район: ${district}, Дата: ${targetDate}</p>
                </div>
              `;
            }
          
            // Обработчик закрытия модального окна
            closeModal.onclick = () => {
              modal.style.display = 'none';
            };
          
            // Закрытие при клике вне модального окна
            modal.onclick = (e) => {
              if (e.target === modal) {
                modal.style.display = 'none';
              }
            };
          
            // Закрытие по клавише Escape
            document.addEventListener('keydown', function closeOnEscape(e) {
              if (e.key === 'Escape') {
                modal.style.display = 'none';
                document.removeEventListener('keydown', closeOnEscape);
              }
            });
          }
          
          // Функция для загрузки объявлений по типу недвижимости
          async function fetchPropertiesByType(propertyType, district, targetDate) {
            console.log('Fetching properties by type:', { propertyType, district, targetDate });
            
            try {
              const response = await fetch('/api/properties-by-type', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                  property_type: propertyType,
                  district: district,
                  target_date: targetDate
                })
              });
              
              console.log('Response status:', response.status);
              
              if (!response.ok) {
                const errorText = await response.text();
                console.error('Response error:', errorText);
                throw new Error('Ошибка при загрузке объявлений');
              }
              
              const data = await response.json();
              console.log('Fetched data:', data);
              return data;
              
            } catch (error) {
              console.error('Fetch error:', error);
              throw error;
            }
          }
          
          function createCustomLegend(distribution, actualDate, usedFile, district) {
            const legendContainer = document.getElementById('property-types-legend');
            if (!legendContainer) return;
          
            // Получаем реальные цвета для кружков
            function getCSSColor(variable) {
              const style = getComputedStyle(document.documentElement);
              return style.getPropertyValue(variable).trim();
            }
          
            const colors = [
              getCSSColor('--primary'),
              getCSSColor('--secondary'),
              getCSSColor('--accent'),
              getCSSColor('--success'),
              '#f59e0b'
            ];
          
            let legendHTML = '<div class="property-types-legend">';
            legendHTML += '<h4 style="margin-bottom: 12px; color: var(--text); font-weight: 600;">Типы недвижимости</h4>';
            
            // Информация о данных
            legendHTML += `
              <div class="property-types-info-panel">
                <div class="property-types-info-date">Данные за: ${actualDate}</div>
                ${usedFile ? `<div class="property-types-info-file">файл: ${usedFile}</div>` : ''}
                <div class="property-types-info-total">Всего объявлений: <strong>${distribution.reduce((sum, item) => sum + item.count, 0)}</strong></div>
              </div>
            `;
            
            // Элементы легенды
            distribution.forEach((item, index) => {
              const color = colors[index % colors.length];
              
              legendHTML += `
                <div class="legend-item-card" data-type="${item.type}" data-count="${item.count}">
                  <div class="legend-color" style="background-color: ${color};"></div>
                  <div style="flex: 1;">
                    <div style="font-weight: 600; color: var(--text); font-size: 0.9em;">${item.type}</div>
                    <div style="font-size: 0.8em; color: var(--muted); display: flex; justify-content: space-between; margin-top: 2px;">
                      <span>${item.percentage.toFixed(2)}%</span>
                      <span style="font-weight: 500;">${item.count} шт.</span>
                    </div>
                  </div>
                </div>
              `;
            });
            
            legendHTML += '</div>';
            legendContainer.innerHTML = legendHTML;
          
            // Обработчики событий
            const legendItems = legendContainer.querySelectorAll('.legend-item-card');
            legendItems.forEach((item, index) => {
              // Hover эффект для диаграммы
              item.addEventListener('mouseenter', function() {
                if (propertyTypesChart) {
                  propertyTypesChart.setActiveElements([{ datasetIndex: 0, index: index }]);
                  propertyTypesChart.update();
                }
              });
              
              item.addEventListener('mouseleave', function() {
                if (propertyTypesChart) {
                  propertyTypesChart.setActiveElements([]);
                  propertyTypesChart.update();
                }
              });
          
              // Клик для открытия модального окна
              item.addEventListener('click', function() {
                const propertyType = this.getAttribute('data-type');
                const count = parseInt(this.getAttribute('data-count'));
                
                // ИСПРАВЛЕНИЕ: Для "Другие" отправляем "Другие"
                const requestType = propertyType === "Другие" ? "Другие" : propertyType;
                
                console.log('Legend click:', { propertyType, requestType, count });
                showPropertiesModal(requestType, district, actualDate, count);
              });
            });
          }
    
          async function generatePropertyTypesChart(district, endDate) {
            const loadingEl = document.getElementById('property-types-loading');
            const containerEl = document.getElementById('property-types-container');
            const errorEl = document.getElementById('property-types-error-message');
            const districtNameEl = document.getElementById('property-types-district-name');
    
            if (!district || !endDate) {
              showPropertyTypesError('Для анализа типов недвижимости нужен район и дата окончания');
              return;
            }
    
            if (districtNameEl) {
              districtNameEl.textContent = district;
            }
    
            if (loadingEl) loadingEl.style.display = 'block';
            if (errorEl) errorEl.style.display = 'none';
            if (containerEl) containerEl.style.display = 'none';
    
            try {
              const propertyTypesData = await fetchPropertyTypesData(district, endDate);
              
              if (propertyTypesData && propertyTypesData.distribution && propertyTypesData.distribution.length > 0) {
                createPropertyTypesChart(propertyTypesData);
                if (containerEl) containerEl.style.display = 'block';
              } else {
                showPropertyTypesError('Нет данных о типах недвижимости для выбранного района и даты');
              }
            } catch (error) {
              showPropertyTypesError(error.message);
              console.error('Ошибка при анализе типов недвижимости:', error);
            } finally {
              if (loadingEl) loadingEl.style.display = 'none';
            }
          }
    
          function showPropertyTypesError(message) {
            const el = document.getElementById('property-types-error-message');
            if (el) {
              el.textContent = message;
              el.style.display = 'block';
            }
          }
    
          /* ============= Analyze button ============= */
          const analyzeBtn = document.getElementById('analyze-btn');
          if (analyzeBtn) analyzeBtn.addEventListener('click', onAnalyze);
    
          async function onAnalyze(){
            const startDate = (document.getElementById('start-date') || {}).value;
            const endDate = (document.getElementById('end-date') || {}).value;
            const district = (districtInput || {}).value?.trim?.();
          
            if (!district) return showError('Пожалуйста, выберите район');
            if (!startDate || !endDate) return showError('Пожалуйста, выберите обе даты');
            if (new Date(startDate) > new Date(endDate)) return showError('Дата начала не может быть позже даты окончания');
          
            const loadingEl = document.getElementById('loading');
            const errorEl = document.getElementById('error-message');
            const resultsEl = document.getElementById('results');
          
            if (loadingEl) loadingEl.style.display = 'block';
            if (errorEl) errorEl.style.display = 'none';
            if (resultsEl) resultsEl.style.display = 'none';
          
            try {
              const response = await fetch('/api/analyze', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ start_date: startDate, end_date: endDate, district, page: currentPage, per_page: perPage })
              });
              if (!response.ok) { const err = await response.json().catch(()=>({})); throw new Error(err.detail || 'Ошибка сервера'); }
              const data = await response.json();
              
              // Получаем данные графика для расчета среднего
              let chartData = [];
              try {
                const chartResponse = await fetch('/api/price-dynamics', {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ start_date: startDate, end_date: endDate, district }) // ← ВАЖНО: передаем district
                });
                if (chartResponse.ok) {
                  chartData = await chartResponse.json();
                }
              } catch (chartError) {
                console.warn('Не удалось получить данные графика:', chartError);
              }
              
              // Добавляем данные графика в payload для расчета среднего
              const payloadWithChart = {
                ...data.data,
                chart_data: chartData,
                chart_avg_change: calculateChartAverage(chartData)
              };
              
              const displayData = prepareDisplayData(payloadWithChart, data.period.start, data.period.end, data.district);
              displayResults(displayData);
              
              // ВАЖНОЕ ИСПРАВЛЕНИЕ: Строим график с правильными данными
              if (chartData && chartData.length > 0) {
                createChart(chartData, district);
                const chartContainer = document.getElementById('chart-container');
                if (chartContainer) chartContainer.style.display = 'block';
              }
              
              // Строим круговую диаграмму типов недвижимости
              generatePropertyTypesChart(district, endDate);
            } catch (error) {
              showError(error.message); console.error(error);
            } finally { if (loadingEl) loadingEl.style.display = 'none'; }
          }
          
          // Вспомогательная функция для расчета среднего по графику
          function calculateChartAverage(chartData) {
            if (!chartData || !Array.isArray(chartData) || chartData.length === 0) {
              return 0;
            }
            
            const validChanges = chartData
              .filter(point => {
                const change = point.avg_price_change;
                return change !== null && change !== undefined && Math.abs(change) <= 150;
              })
              .map(point => point.avg_price_change);
            
            if (validChanges.length === 0) {
              return 0;
            }
            
            const sum = validChanges.reduce((total, change) => total + change, 0);
            return sum / validChanges.length;
          }
    
          function showError(message) {
            const el = document.getElementById('error-message');
            if (el) { el.textContent = message; el.style.display = 'block'; }
            const loading = document.getElementById('loading');
            if (loading) loading.style.display = 'none';
          }
    
          /* prepareDisplayData and presentation helpers (copied from original analyst logic) */
          function prepareDisplayData(payload, startDate, endDate, district) {
            const data = payload || {};
          
            const formatSizeFromItem = (it) => {
              if (!it) return '';
              const candidates = [it.size, it.Size, it.area, it.Area, it['Size'], it['size'], it['Area (sqft)']];
              for (let v of candidates) {
                if (v !== undefined && v !== null && String(v).trim() !== '') {
                  let s = String(v).trim();
                  if (/^\d+(\.\d+)?$/.test(s)) s = `${s} sqft`;
                  return s;
                }
              }
              return '';
            };
          
            const formatPriceFromItem = (it) => {
              if (!it) return '';
              const val = it.price ?? it.Price ?? it.initial_price ?? it.amount ?? '';
              const cur = it.currency ?? it.Currency ?? '';
              if (val === '' || val === null || val === undefined) return '';
              return `${val} ${cur}`.trim();
            };
          
            const attachCurrency = (priceStr, currency) => {
              if (!priceStr && priceStr !== 0) return '';
              const s = String(priceStr).trim();
              if (s === '') return '';
              if (/[A-Za-z]/.test(s)) return s;
              return currency ? `${s} ${currency}` : s;
            };
          
            // ВАЖНОЕ ИЗМЕНЕНИЕ: Убираем старый расчет среднего по объявлениям
            // и используем среднее по графику из данных API
            let avgPriceChange = 0;
            
            // Если в ответе API есть данные о среднем изменении по графику, используем их
            if (payload.chart_avg_change !== undefined) {
              avgPriceChange = payload.chart_avg_change;
            } else {
              // Запасной вариант: считаем по точкам графика если они есть в payload
              if (payload.chart_data && Array.isArray(payload.chart_data)) {
                const validChanges = payload.chart_data
                  .filter(point => {
                    const change = point.avg_price_change;
                    return change !== null && change !== undefined && Math.abs(change) <= 150;
                  })
                  .map(point => point.avg_price_change);
                
                if (validChanges.length > 0) {
                  avgPriceChange = validChanges.reduce((sum, change) => sum + change, 0) / validChanges.length;
                }
              }
            }
          
            const stats = {
              current_ads: data.current_ads?.total || 0,
              disappeared_ads: data.disappeared_ads?.total || 0,
              price_changes: data.price_changes?.total || 0,
              avg_price_change: avgPriceChange
            };
          
            const mapCurrentAd = (raw) => {
              const title = raw.title || raw.Title || raw.name || raw.header || '';
              const type = raw.property_type || raw['Property type'] || raw.type || '';
              const location = raw.location || raw.Location || raw.region || '';
              const areaStr = formatSizeFromItem(raw);
              const bedrooms = raw.bedrooms ?? raw.Bedrooms ?? raw.rooms ?? '';
              const bathrooms = raw.bathrooms ?? raw.Bathrooms ?? raw.baths ?? '';
              const url = raw.url || raw.Link || raw.link || raw.href || '#';
              const price = formatPriceFromItem(raw);
              const date = raw.date || endDate;
              
              return { 
                title, 
                type, 
                district: location, 
                area: areaStr, 
                size: areaStr, 
                bedrooms, 
                bathrooms, 
                url, 
                price,
                date,
                _raw: raw 
              };
            };
          
            const mapDisappearedAd = (raw) => {
              const title = raw.title || raw.Title || raw.name || raw.header || '';
              const type = raw.property_type || raw['Property type'] || raw.type || '';
              const location = raw.location || raw.Location || raw.region || '';
              const areaStr = formatSizeFromItem(raw);
              const bedrooms = raw.bedrooms ?? raw.Bedrooms ?? raw.rooms ?? '';
              const bathrooms = raw.bathrooms ?? raw.Bathrooms ?? raw.baths ?? '';
              const url = raw.url || raw.Link || raw.link || raw.href || '#';
              const initial_price = formatPriceFromItem(raw);
              const date_change = raw.date_change || raw['Date Change'] || raw.DateChange || '';
              
              return { 
                title, 
                type, 
                district: location, 
                area: areaStr, 
                size: areaStr, 
                bedrooms, 
                bathrooms, 
                url, 
                initial_price, 
                disappeared_date: date_change, 
                _raw: raw 
              };
            };
          
            const mapChangeItem = (raw) => {
              const base = mapCurrentAd(raw);
              const currency = raw.currency || raw.Currency || '';
              
              const rawHistory = (raw.history || []);
              const filteredHistory = rawHistory.map(h => {
                const cp = (h.change_percent !== undefined) ? (typeof h.change_percent === 'number' ? h.change_percent : parseFloat(String(h.change_percent).replace(',', '.'))) : NaN;
                return { ...h, change_percent: cp };
              }).filter(h => !isNaN(h.change_percent) && Math.abs(h.change_percent) <= 150)
                .map(h => ({
                  ...h,
                  old_price: attachCurrency(h.old_price ?? h.old ?? h.from_price ?? '', currency),
                  new_price: attachCurrency(h.new_price ?? h.new ?? h.to_price ?? '', currency),
                  direction: h.direction || (h.change_percent >= 0 ? '↑' : '↓'),
                  change_percent: h.change_percent
                }));
          
              return { ...base, history: filteredHistory };
            };
          
            // Build result sets
            const current_ads = {
              data: (data.current_ads?.data || []).map(mapCurrentAd),
              pagination: { 
                page: data.current_ads?.page || 1, 
                per_page: data.current_ads?.per_page || 25, 
                total_pages: data.current_ads?.total_pages || 1, 
                total: data.current_ads?.total || 0 
              }
            };
          
            const disappeared_ads = {
              data: (data.disappeared_ads?.data || []).map(mapDisappearedAd),
              pagination: { 
                page: data.disappeared_ads?.page || 1, 
                per_page: data.disappeared_ads?.per_page || 25, 
                total_pages: data.disappeared_ads?.total_pages || 1, 
                total: data.disappeared_ads?.total || 0 
              }
            };
          
            const price_changes = {
              data: (data.price_changes?.data || []).map(mapChangeItem).filter(item => (item.history && item.history.length > 0)),
              pagination: { 
                page: data.price_changes?.page || 1, 
                per_page: data.price_changes?.per_page || 25, 
                total_pages: data.price_changes?.total_pages || 1, 
                total: data.price_changes?.total || 0 
              }
            };
          
            return {
              period: { start: startDate, end: endDate },
              district,
              stats,
              current_ads,
              disappeared_ads,
              price_changes
            };
          }
          
    
          function displayResults(data) {
            currentData = data; 
            currentPage = 1;
            const periodInfo = document.getElementById('period-info');
            if (periodInfo) periodInfo.textContent = `Анализ района: ${data.district} (с ${data.period.start} по ${data.period.end})`;
            
            // Показать выбранный район над графиком
            const chartDistrictEl = document.getElementById('chart-district-name');
            if (chartDistrictEl) chartDistrictEl.textContent = data.district || 'Дубай';
            
            const statsEl = document.getElementById('stats');
            if (statsEl) {
              statsEl.innerHTML = `
                <div class="stat-card"><h3>Актуальные объявления</h3><p id="current-ads-count">${data.stats.current_ads}</p></div>
                <div class="stat-card"><h3>Проданные</h3><p id="disappeared-ads-count">${data.stats.disappeared_ads}</p></div>
                <div class="stat-card"><h3>Изменения цен</h3><p id="changes-ads-count">${data.stats.price_changes}</p></div>
                <div class="stat-card">
                  <h3>Среднее изменение</h3>
                  <div class="trend ${data.stats.avg_price_change >= 0 ? 'up' : 'down'}" id="avg-change-trend">
                    <span>${data.stats.avg_price_change >= 0 ? '▲' : '▼'}</span>
                    <span>${data.stats.avg_price_change >= 0 ? '+' : ''}${data.stats.avg_price_change.toFixed(2)}%</span>
                  </div>
                </div>`;
            }
          
            // Обновляем счетчики вкладок
            const currentCount = document.getElementById('current-tab-count');
            const disCount = document.getElementById('disappeared-tab-count');
            const chCount = document.getElementById('changes-tab-count');
            
            if (currentCount) currentCount.textContent = data.stats.current_ads;
            if (disCount) disCount.textContent = data.stats.disappeared_ads;
            if (chCount) chCount.textContent = data.stats.price_changes;
          
            updateTabContent();
            const resultsEl = document.getElementById('results');
            if (resultsEl) resultsEl.style.display = 'block';
          }
    
          function updateTabContent() {
            if (!currentData) return;
            let contentData = [], paginationData = { total: 0, total_pages: 1 };
            
            if (currentTab === 'current') { 
              contentData = currentData.current_ads.data; 
              paginationData = currentData.current_ads.pagination; 
            }
            else if (currentTab === 'disappeared') { 
              contentData = currentData.disappeared_ads.data; 
              paginationData = currentData.disappeared_ads.pagination; 
            }
            else if (currentTab === 'changes') { 
              contentData = currentData.price_changes.data; 
              paginationData = currentData.price_changes.pagination; 
            }
          
            const contentElement = document.getElementById(`${currentTab}-content`);
            if (!contentElement) return;
            contentElement.innerHTML = '';
            
            const paginationInfo = document.createElement('div');
            paginationInfo.className = 'pagination-info';
            paginationInfo.textContent = `Показано ${contentData.length} из ${paginationData.total} записей (страница ${currentPage} из ${paginationData.total_pages})`;
            contentElement.appendChild(paginationInfo);
          
            if (!contentData || contentData.length === 0) {
              const empty = document.createElement('div');
              empty.className = 'result-item';
              
              let emptyMessage = 'Нет данных в выбранном периоде';
              if (currentTab === 'current') {
                emptyMessage = 'Нет актуальных объявлений для выбранного района и даты';
              } else if (currentTab === 'disappeared') {
                emptyMessage = 'Нет проданных объявлений в выбранном периоде';
              } else if (currentTab === 'changes') {
                emptyMessage = 'Нет изменений цен в выбранном периоде';
              }
              
              empty.innerHTML = `<div class="meta">${emptyMessage}</div>`;
              contentElement.appendChild(empty);
            } else {
              contentData.forEach(item => {
                if (currentTab === 'current') {
                  contentElement.innerHTML += `
                    <div class="result-item">
                      <h3>${item.title || 'Без названия'}</h3>
                      <div class="meta">
                        <span class="chip"><b>Тип:</b> ${item.type || 'Не указан'}</span>
                        <span class="chip"><b>Район:</b> ${item.district || 'Не указан'}</span>
                        ${item.price ? `<span class="chip"><b>Цена:</b> ${item.price}</span>` : ''}
                        ${item.area ? `<span class="chip"><b>Площадь:</b> ${item.area}</span>` : ''}
                        ${item.bedrooms ? `<span class="chip"><b>Спальни:</b> ${item.bedrooms}</span>` : ''}
                        ${item.bathrooms ? `<span class="chip"><b>Ванные:</b> ${item.bathrooms}</span>` : ''}
                        ${item.date ? `<span class="chip"><b>Дата:</b> ${item.date}</span>` : ''}
                      </div>
                      ${item.url && item.url !== '#' ? `<a class="link" href="${item.url}" target="_blank" rel="noopener">Ссылка на объявление</a>` : ''}
                    </div>`;
                } else if (currentTab === 'disappeared') {
                  contentElement.innerHTML += `
                    <div class="result-item">
                      <h3>${item.title || 'Без названия'}</h3>
                      <div class="meta">
                        <span class="chip"><b>Тип:</b> ${item.type || 'Не указан'}</span>
                        <span class="chip"><b>Район:</b> ${item.district || 'Не указан'}</span>
                        ${item.initial_price ? `<span class="chip"><b>Цена:</b> ${item.initial_price}</span>` : ''}
                        ${item.area ? `<span class="chip"><b>Площадь:</b> ${item.area}</span>` : ''}
                        ${item.bedrooms ? `<span class="chip"><b>Спальни:</b> ${item.bedrooms}</span>` : ''}
                        ${item.bathrooms ? `<span class="chip"><b>Ванные:</b> ${item.bathrooms}</span>` : ''}
                        ${item.disappeared_date ? `<span class="chip"><b>Продано:</b> ${item.disappeared_date}</span>` : ''}
                      </div>
                      ${item.url && item.url !== '#' ? `<a class="link" href="${item.url}" target="_blank" rel="noopener">Ссылка на объявление</a>` : ''}
                    </div>`;
                } else if (currentTab === 'changes') {
                  let changesHTML = '';
                  if (item.history && item.history.length > 0) {
                    item.history.forEach(change => {
                      const up = change.direction === '↑';
                      changesHTML += `
                        <div class="chip" style="${up ? 'color:#0ea44b;background:rgba(14,164,75,.12);' : 'color:#ef4444;background:rgba(239,68,68,.12);'}">
                          <b>${change.from_date || ''} → ${change.to_date || ''}:</b> ${change.old_price} → ${change.new_price}
                          <span style="font-weight:800;margin-left:6px;">(${change.direction}${Math.abs(change.change_percent).toFixed(2)}%)</span>
                        </div>`;
                    });
                  }
                  contentElement.innerHTML += `
                    <div class="result-item">
                      <h3>${item.title || 'Без названия'}</h3>
                      <div class="meta">
                        <span class="chip"><b>Тип:</b> ${item.type || 'Не указан'}</span>
                        <span class="chip"><b>Район:</b> ${item.district || 'Не указан'}</span>
                        ${item.area ? `<span class="chip"><b>Площадь:</b> ${item.area}</span>` : ''}
                      </div>
                      <div class="meta">${changesHTML}</div>
                      ${item.url && item.url !== '#' ? `<a class="link" href="${item.url}" target="_blank" rel="noopener">Ссылка на объявление</a>` : ''}
                    </div>`;
                }
              });
            }
          
            if (paginationData.total_pages > 1) {
              const pagination = document.createElement('div');
              pagination.className = 'pagination';
          
              const prevLink = document.createElement('a');
              prevLink.className = `page-link ${currentPage === 1 ? 'disabled' : ''}`; 
              prevLink.href = '#'; 
              prevLink.textContent = '«';
              prevLink.addEventListener('click', (e) => { 
                e.preventDefault(); 
                if (currentPage > 1) { 
                  currentPage--; 
                  loadPage(currentPage); 
                } 
              });
              pagination.appendChild(prevLink);
          
              const startPage = Math.max(1, currentPage - 2);
              const endPage = Math.min(paginationData.total_pages, currentPage + 2);
              for (let i = startPage; i <= endPage; i++) {
                const pageLink = document.createElement('a');
                pageLink.className = `page-link ${i === currentPage ? 'active' : ''}`; 
                pageLink.href = '#'; 
                pageLink.textContent = i;
                pageLink.addEventListener('click', (e) => { 
                  e.preventDefault(); 
                  currentPage = i; 
                  loadPage(currentPage); 
                });
                pagination.appendChild(pageLink);
              }
          
              const nextLink = document.createElement('a');
              nextLink.className = `page-link ${currentPage === paginationData.total_pages ? 'disabled' : ''}`; 
              nextLink.href = '#'; 
              nextLink.textContent = '»';
              nextLink.addEventListener('click', (e) => { 
                e.preventDefault(); 
                if (currentPage < paginationData.total_pages) { 
                  currentPage++; 
                  loadPage(currentPage); 
                } 
              });
              pagination.appendChild(nextLink);
          
              contentElement.appendChild(pagination);
            }
          
            async function loadPage(page) {
              const startDate = (document.getElementById('start-date') || {}).value;
              const endDate = (document.getElementById('end-date') || {}).value;
              const district = (districtInput || {}).value?.trim?.();
              const loading = document.getElementById('loading');
              if (loading) loading.style.display = 'block';
              try {
                const response = await fetch('/api/analyze', {
                  method: 'POST', 
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ 
                    start_date: startDate, 
                    end_date: endDate, 
                    district, 
                    page, 
                    per_page: perPage 
                  })
                });
                if (!response.ok) { 
                  const errorData = await response.json().catch(()=>({})); 
                  throw new Error(errorData.detail || 'Ошибка сервера'); 
                }
                const data = await response.json();
                const displayData = prepareDisplayData(data.data, data.period.start, data.period.end, data.district);
                
                // Обновляем только соответствующий раздел данных
                switch (currentTab) {
                  case 'current': 
                    currentData.current_ads = displayData.current_ads; 
                    break;
                  case 'disappeared': 
                    currentData.disappeared_ads = displayData.disappeared_ads; 
                    break;
                  case 'changes': 
                    currentData.price_changes = displayData.price_changes; 
                    break;
                }
                updateTabContent();
              } catch (error) { 
                showError(error.message); 
                console.error(error); 
              }
              finally { 
                if (loading) loading.style.display = 'none'; 
              }
            }
          }
          function autoLoadAnalyticsFromParams() {
            const params = parseUrlParams();
            
            if (params.district) {
              console.log('Auto-loading analytics for district:', params.district);
              
              // Заполняем поле района
              const districtInput = document.getElementById('district-input');
              if (districtInput) {
                districtInput.value = params.district;
                selectedDistrict = params.district;
                console.log('District set to:', params.district);
              }
              
              // Заполняем даты если они есть
              if (params.startDate && params.endDate) {
                const startDateInput = document.getElementById('start-date');
                const endDateInput = document.getElementById('end-date');
                
                if (startDateInput && endDateInput) {
                  startDateInput.value = params.startDate;
                  endDateInput.value = params.endDate;
                  
                  // Обновляем Flatpickr если он инициализирован
                  try {
                    if (window.flatpickr) {
                      const startPicker = startDateInput._flatpickr;
                      const endPicker = endDateInput._flatpickr;
                      if (startPicker) startPicker.setDate(params.startDate);
                      if (endPicker) endPicker.setDate(params.endDate);
                    }
                  } catch (e) {
                    console.warn('Flatpickr update error:', e);
                  }
                  
                  console.log('Dates set to:', params.startDate, params.endDate);
                  
                  // Автоматически запускаем анализ с задержкой
                  setTimeout(() => {
                    console.log('Auto-triggering analysis...');
                    if (typeof onAnalyze === 'function') {
                      onAnalyze();
                    }
                  }, 1500);
                }
              }
            }
          }
          // Автоматическая загрузка аналитики при загрузке страницы
          document.addEventListener('DOMContentLoaded', function() {
            // Ждем полной инициализации всех компонентов
            setTimeout(() => {
              console.log('Auto-loading analytics from URL params...');
              autoLoadAnalyticsFromParams();
            }, 1000);
          });
        })(); // end analystModule
      } // end if analyst page exists
        /* =========================
        STATISTICS PAGE CHART FUNCTIONALITY
        ========================= */
        if (window.location.pathname.includes('/statistics')) {
          (function statisticsChartModule() {
            console.log('=== STATISTICS CHART MODULE INITIALIZED ===');
            
            let statisticsChart = null;
            let currentStatisticsPeriod = null;
            let chartDataCache = null; // Кэш данных графика
            let isChartBuilt = false; // Флаг построения графикаnull;

          // Функция для построения графика на странице статистики
          async function generateStatisticsChart(startDate, endDate) {
            console.log('🔄 Building statistics chart for period:', startDate, 'to', endDate);
            
            const chartLoading = document.getElementById('chart-loading');
            const chartContainer = document.getElementById('chart-container');
            const chartError = document.getElementById('chart-error-message');

            // Проверяем даты
            if (!startDate || !endDate) {
              showChartError('Пожалуйста, выберите обе даты для графика');
              return;
            }

            if (new Date(startDate) > new Date(endDate)) {
              showChartError('Дата начала не может быть позже даты окончания');
              return;
            }

            // Показываем загрузку
            if (chartLoading) chartLoading.style.display = 'block';
            if (chartError) chartError.style.display = 'none';
            if (chartContainer) chartContainer.style.display = 'none';

            try {
              // Загружаем данные для всего Дубая (БЕЗ указания района)
              const chartData = await fetchChartDataForStatistics(startDate, endDate);
              console.log('📊 Chart data received:', chartData);
              
              if (chartData && chartData.length > 0) {
                createStatisticsChart(chartData);
                if (chartContainer) chartContainer.style.display = 'block';
                console.log('✅ Chart created successfully');
              } else {
                showChartError('Нет данных для построения графика в выбранном периоде');
                console.log('❌ No chart data available');
              }
            } catch (error) {
              showChartError(error.message);
              console.error('❌ Chart error:', error);
            } finally {
              if (chartLoading) chartLoading.style.display = 'none';
            }
          }

          // Функция для загрузки данных графика (БЕЗ фильтрации по району)
          async function fetchChartDataForStatistics(startDate, endDate) {
            try {
              console.log('📡 Fetching chart data from API...');
              
              const response = await fetch('/api/price-dynamics', {
                method: 'POST',
                headers: { 
                  'Content-Type': 'application/json' 
                },
                body: JSON.stringify({
                  start_date: startDate,
                  end_date: endDate
                  // ВАЖНО: не передаем district - значит берем ВСЕ данные Дубая
                })
              });
              
              console.log('📡 API response status:', response.status);
              
              if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `Ошибка сервера: ${response.status}`);
              }
              
              const data = await response.json();
              console.log('📊 Data received, points count:', data.length);
              return data;
              
            } catch (error) {
              console.error('❌ Fetch error:', error);
              throw error;
            }
          }

          // Функция создания графика для статистики
          function createStatisticsChart(chartData) {
            const canvas = document.getElementById('price-chart');
            if (!canvas) {
              console.error('❌ Canvas element not found');
              return;
            }
            
            if (!window.Chart) {
              console.error('❌ Chart.js library not loaded');
              showChartError('Библиотека графиков не загружена');
              return;
            }
            
            const ctx = canvas.getContext('2d');
            
            // Уничтожаем старый график если существует
            if (statisticsChart) {
              console.log('🗑️ Destroying previous chart');
              statisticsChart.destroy();
              statisticsChart = null;
            }
          
            // Сохраняем данные в кэш
            chartDataCache = chartData;
          
            // Безопасная фильтрация данных
            const safeChartData = (chartData || []).filter(item => {
              const num = (typeof item.avg_price_change === 'number') 
                ? item.avg_price_change 
                : parseFloat(String(item.avg_price_change).replace(',', '.'));
              
              if (isNaN(num)) return false;
              return Math.abs(num) <= 150;
            });
          
            console.log('📈 Filtered chart data:', safeChartData.length, 'points');
          
            const labels = safeChartData.map(item => {
              try {
                const date = new Date(item.date);
                return date.toLocaleDateString('ru-RU');
              } catch (e) {
                return item.date;
              }
            });
            
            const data = safeChartData.map(item => item.avg_price_change);
          
            // ВАЖНО: Принудительно показываем контейнер
            const chartContainer = document.getElementById('chart-container');
            if (chartContainer) {
              chartContainer.style.display = 'block';
            }
          
            // Создаем график с исправленными настройками
            statisticsChart = new Chart(ctx, {
              type: 'line',
              data: {
                labels: labels,
                datasets: [{
                  label: 'Среднее изменение цен (%)',
                  data: data,
                  borderColor: 'rgb(139, 92, 246)',
                  backgroundColor: 'rgba(139, 92, 246, 0.1)',
                  borderWidth: 3,
                  fill: true,
                  tension: 0.4,
                  pointBackgroundColor: 'rgb(139, 92, 246)',
                  pointBorderColor: 'white',
                  pointBorderWidth: 2,
                  pointRadius: 5,
                  pointHoverRadius: 7
                }]
              },
              options: {
                responsive: true,
                maintainAspectRatio: true,
                aspectRatio: 2,
                layout: {
                  padding: {
                    top: 10,
                    right: 15,
                    bottom: 50,
                    left: 15
                  }
                },
                plugins: {
                  title: {
                    display: true,
                    text: `Динамика среднего изменения цен на недвижимость в Дубае`,
                    font: { 
                      size: 16, 
                      weight: 'bold' 
                    },
                    padding: {
                      top: 0,
                      bottom: 20
                    }
                  },
                  tooltip: {
                    callbacks: {
                      label: function(context) {
                        const value = context.parsed.y;
                        return `Изменение: ${value > 0 ? '+' : ''}${value.toFixed(2)}%`;
                      }
                    }
                  },
                  legend: {
                    display: true,
                    position: 'top',
                    labels: {
                      padding: 15,
                      boxWidth: 12
                    }
                  }
                },
                scales: {
                  y: {
                    beginAtZero: false,
                    title: { 
                      display: true, 
                      text: 'Изменение цен (%)',
                      padding: { top: 0, bottom: 0 }
                    },
                    ticks: {
                      callback: function(value) {
                        return (value > 0 ? '+' : '') + value.toFixed(1) + '%';
                      },
                      padding: 8
                    },
                    grid: {
                      color: 'rgba(255, 255, 255, 0.1)',
                      drawBorder: true
                    }
                  },
                  x: {
                    title: { 
                      display: true, 
                      text: 'Дата',
                      padding: { top: 10, bottom: 0 }
                    },
                    ticks: {
                      maxRotation: 45,
                      minRotation: 45,
                      padding: 10,
                      autoSkip: true,
                      maxTicksLimit: 20
                    },
                    grid: {
                      color: 'rgba(255, 255, 255, 0.1)',
                      drawBorder: true
                    }
                  }
                },
                interaction: {
                  intersect: false,
                  mode: 'index'
                },
                elements: {
                  point: {
                    hoverRadius: 8
                  }
                }
              }
            });
          
            // Устанавливаем флаг построения
            isChartBuilt = true;
            window.statisticsChart = statisticsChart; // Сохраняем в глобальной области
          
            console.log('✅ Chart created with', data.length, 'data points');
            
            // Принудительно обновляем размеры
            setTimeout(() => {
              if (statisticsChart) {
                statisticsChart.resize();
              }
            }, 100);
          }
          
          

          function showChartError(message) {
            const el = document.getElementById('chart-error-message');
            if (el) {
              el.textContent = message;
              el.style.display = 'block';
              console.error('❌ Chart error:', message);
            }
          }
          
          // Функция для восстановления графика при возврате на вкладку
          function restoreChart() {
            console.log('🔧 Restoring chart...');
            
            const chartContainer = document.getElementById('chart-container');
            const chartLoading = document.getElementById('chart-loading');
            const chartError = document.getElementById('chart-error-message');
            
            if (chartContainer) {
              chartContainer.style.display = 'block';
            }
            if (chartLoading) {
              chartLoading.style.display = 'none';
            }
            if (chartError) {
              chartError.style.display = 'none';
            }
            
            // Принудительно обновляем размеры
            setTimeout(() => {
              if (statisticsChart) {
                statisticsChart.resize();
                console.log('✅ Chart restored and resized');
              }
            }, 200);
          }

          // Функция для обновления графика при изменении периода
          function updateChartForCurrentPeriod() {
            console.log('🔄 Updating chart for current period...');
            console.log('📊 Current period data:', window.currentStatisticsPeriod);
            
            if (!window.currentStatisticsPeriod) {
              console.error('❌ No period data available');
              return;
            }
            
            let startDate, endDate;
            
            // ВСЕГДА используем даты из currentStatisticsPeriod
            startDate = window.currentStatisticsPeriod.start_date;
            endDate = window.currentStatisticsPeriod.end_date;
            
            console.log('📅 Using period from API:', startDate, 'to', endDate);
            
            // Форматируем даты для API
            const formatDate = (date) => {
              if (typeof date === 'string') return date;
              if (date instanceof Date) return date.toISOString().split('T')[0];
              return date;
            };
            
            // Восстанавливаем отображение перед построением
            restoreChart();
            
            generateStatisticsChart(formatDate(startDate), formatDate(endDate));
          }

          // Сохраняем функции в глобальной области видимости для использования в других функциях
          window.updateChartForCurrentPeriod = updateChartForCurrentPeriod;
          window.currentStatisticsPeriod = currentStatisticsPeriod;

              // Функция для принудительного перестроения графика (только при изменении периода)
          function rebuildChartForNewPeriod() {
            console.log('🔄 Period changed, rebuilding chart...');
            isChartBuilt = false; // Сбрасываем флаг
            chartDataCache = null; // Очищаем кэш
            
            if (window.currentStatisticsPeriod && window.updateChartForCurrentPeriod) {
              window.updateChartForCurrentPeriod();
            }
          }

          // Перехватываем функцию loadStatisticsWithCustomPeriod чтобы перестраивать график при изменении периода
          const originalLoadStatisticsWithCustomPeriod = window.loadStatisticsWithCustomPeriod;
          if (originalLoadStatisticsWithCustomPeriod) {
            window.loadStatisticsWithCustomPeriod = function() {
              console.log('📅 Custom period changed, will rebuild chart');
              rebuildChartForNewPeriod(); // Перестраиваем график
              return originalLoadStatisticsWithCustomPeriod.apply(this, arguments);
            };
          }
          // Инициализация при загрузке модуля
          console.log('✅ Statistics chart module loaded');
          // Отслеживаем видимость вкладки
          function setupTabVisibilityHandler() {
            // Используем MutationObserver для отслеживания изменений класса active
            const overviewTab = document.getElementById('overview-tab');
            
            if (overviewTab) {
              const observer = new MutationObserver(function(mutations) {
                mutations.forEach(function(mutation) {
                  if (mutation.attributeName === 'class') {
                    const isActive = overviewTab.classList.contains('active');
                    if (isActive && window.currentStatisticsPeriod && !statisticsChart) {
                      console.log('👀 Overview tab became active, restoring chart...');
                      setTimeout(() => {
                        updateChartForCurrentPeriod();
                      }, 300);
                    }
                  }
                });
              });
              
              observer.observe(overviewTab, {
                attributes: true,
                attributeFilter: ['class']
              });
            }
          }

          // Инициализируем при загрузке
          setTimeout(setupTabVisibilityHandler, 1000);
        })();
      }
      
    })(); // end globalScope
    