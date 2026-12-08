const map = L.map('map', { zoomControl: false }).setView([51.4416, 5.4697], 13);
L.control.zoom({ position: 'topright' }).addTo(map);


L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors',
    className: 'map-tiles'
}).addTo(map);


const marker = L.circleMarker([51.4416, 5.4697], {
    radius: 10, color: '#ffffff', weight: 2, fillColor: '#4b5563', fillOpacity: 1
}).addTo(map);

marker.bindPopup("Eindhoven - Air Quality Monitoring Location");
marker.bindTooltip('No data', { permanent: true, direction: 'bottom', className: 'map-label' });

const legend = L.control({ position: 'bottomleft' });

legend.onAdd = function () {
    const div = L.DomUtil.create('div', 'map-legend');
    div.innerHTML = `
        <h4>Legend: air quality index</h4>
        <div><span class="dot" style="background:#00e400"></span>0-50 Good</div>
        <div><span class="dot" style="background:#ffff00"></span>51-100 Moderate</div>
        <div><span class="dot" style="background:#ff7e00"></span>101-150 Unhealthy for sensitive groups</div>
        <div><span class="dot" style="background:#ff0000"></span>151-200 Unhealthy</div>
        <div><span class="dot" style="background:#8f3f97"></span>201-300 Very unhealthy</div>
        <div><span class="dot" style="background:#7e0023"></span>301-500 Hazardous</div>
        <div><span class="dot no-data"></span>No data or offline</div>
    `;
    return div;
};

legend.addTo(map);



const AQI_LEVELS = [
  { max: 50,  key: 'good',      label: 'Good',
    tip: 'Air quality is good. Enjoy outdoor activities.' },
  { max: 100, key: 'moderate',  label: 'Moderate',
    tip: 'Acceptable for most people. Very sensitive people may want to limit long outdoor exertion.' },
  { max: 150, key: 'sensitive', label: 'Unhealthy for sensitive groups',
    tip: 'People with asthma, children and older adults should reduce outdoor exertion.' },
  { max: 200, key: 'unhealthy', label: 'Unhealthy',
    tip: 'Everyone should reduce prolonged outdoor exertion.' },
  { max: 300, key: 'very',      label: 'Very unhealthy',
    tip: 'Avoid outdoor activity. Keep windows closed.' },
  { max: 500, key: 'hazardous', label: 'Hazardous',
    tip: 'Stay indoors and avoid all physical activity outside.' },
];

const LEVEL_COLORS = { good:'#22c55e', moderate:'#facc15', sensitive:'#f97316',
                       unhealthy:'#ef4444', very:'#8b3fa8', hazardous:'#7f1d1d' };

const STALE_MS = 2 * 60 * 60 * 1000;   

const byId = id => {
  const el = document.getElementById(id);
  if (!el) { console.warn('Missing element id:', id); return { dataset: {}, style: {} }; }
  return el;
};
const getLevel = aqi => AQI_LEVELS.find(l => aqi <= l.max) || AQI_LEVELS[AQI_LEVELS.length - 1];
const fmt = (v, unit) => (v === null || v === undefined) ? '--' : v.toFixed(1) + ' ' + unit;

function setBar(barId, textId, subAqi, conc) {
  const level = getLevel(subAqi);
  byId(barId).dataset.level = level.key;
  byId(barId).style.width = Math.min(subAqi / 300 * 100, 100) + '%';
  byId(textId).textContent = conc.toFixed(1) + ' µg/m³ · ' + level.label;
}

function showNoData() {
  byId('aqi-badge').dataset.level = 'nodata';
  byId('aqi-label').textContent = 'No data';
  byId('aqi-value').textContent = '--';
  for (const id of ['pm1', 'pm25', 'pm10']) {
    byId(id + '-bar').dataset.level = 'nodata';
    byId(id + '-bar').style.width = '0';
    byId(id + '-text').textContent = '--';
  }
  for (const id of ['temperature', 'humidity', 'pressure', 'updated']) {
    byId(id).textContent = '--';
  }
  byId('health-tip').textContent = 'The sensor has no recent data.';
  marker.setStyle({ fillColor: '#4b5563' });
  marker.setTooltipContent('No data');
}

async function loadCurrent() {
  try {
    const res = await fetch('/api/readings/latest/');
    if (!res.ok) throw new Error('no data');
    const d = await res.json();

    const updated = new Date(d.updated);
    if (Date.now() - updated.getTime() > STALE_MS) throw new Error('stale');

    const level = getLevel(d.aqi);
    byId('aqi-badge').dataset.level = level.key;
    byId('aqi-label').textContent = level.label;
    byId('aqi-value').textContent = d.aqi;
    byId('health-tip').textContent = level.tip;
    marker.setStyle({ fillColor: LEVEL_COLORS[level.key] });
    marker.setTooltipContent(level.label);

    setBar('pm25-bar', 'pm25-text', d.pm25_aqi, d.pm25);
    setBar('pm10-bar', 'pm10-text', d.pm10_aqi, d.pm10);

        if (d.pm1 !== null && d.pm1 !== undefined) {
      byId('pm1-bar').dataset.level = getLevel(d.pm25_aqi).key;
      byId('pm1-bar').style.width = Math.min(d.pm1 / 50 * 100, 100) + '%';
      byId('pm1-text').textContent = d.pm1.toFixed(1) + ' µg/m³';
    }
    byId('temperature').textContent = fmt(d.temperature, '°C');
    byId('humidity').textContent = fmt(d.humidity, '%');
    byId('pressure').textContent = fmt(d.pressure, 'hPa');
    byId('updated').textContent = updated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  } catch (e) {
    showNoData();
  }
}

loadCurrent();
setInterval(loadCurrent, 60000);   

async function loadForecast() {
  const res = await fetch('/api/forecast/');
  const d = await res.json();
  if (!d.points) { /* show "Not enough data yet" in the card */ return; }
  forecastChart.data.labels = d.points.map(p => new Date(p.time).getHours() + ':00');
  forecastChart.data.datasets[0].data = d.points.map(p => p.aqi);
  forecastChart.update();
}
loadForecast();
setInterval(loadForecast, 300000);