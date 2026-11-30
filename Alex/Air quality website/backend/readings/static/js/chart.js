const ctx = document.getElementById('myChart');

const levels = [
  { max: 50,  color: '#00e40040' }, // Good
  { max: 100, color: '#ffff0040' }, // Moderate
  { max: 150, color: '#ff7e0040' }, // Unhealthy for sensitive groups
  { max: 200, color: '#ff000040' }, // Unhealthy
  { max: 300, color: '#8f3f9760' }, // Very unhealthy
  { max: 500, color: '#7e002360' }  // Hazardous
];

// Plugin that paints the colored bands behind the line
const aqiBands = {
  id: 'aqiBands',
  beforeDatasetsDraw(chart) {
    const { ctx, chartArea, scales: { y } } = chart;
    let previousMax = 0;
    levels.forEach(level => {
      const top = y.getPixelForValue(level.max);
      const bottom = y.getPixelForValue(previousMax);
      ctx.fillStyle = level.color;
      ctx.fillRect(chartArea.left, top, chartArea.right - chartArea.left, bottom - top);
      previousMax = level.max;
    });
  }
};

let historyRange = '24h';
let historyTimes = [];

const historyChart = new Chart(ctx, {
  type: 'line',
  data: {
    labels: [],
    datasets: [{
      data: [],
      borderColor: 'white',
      borderWidth: 2,
      tension: 0.3,
      // draw a dot only for isolated points, so a single hour of data is still visible
      pointRadius: c => {
        const d = c.dataset.data, i = c.dataIndex;
        return (d[i - 1] == null && d[i + 1] == null) ? 3 : 0;
      },
      pointBackgroundColor: 'white'
    }]
  },
  options: {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          title: items => historyTimes[items[0].dataIndex] || ''
        }
      }
    },
    scales: {
      x: {
        grid: { display: false },
        border: { color: 'white' },
        ticks: {
          color: 'white',
          autoSkip: false,
          maxRotation: 0,
          callback: (value, index, ticks) =>
            index === 0 ? (historyRange === '7d' ? '7 days ago' : '24 h ago')
            : index === ticks.length - 1 ? 'now' : ''
        }
      },
      y: {
        min: 0,
        max: 500,
        grid: { display: false },
        border: { color: 'white' },
        ticks: { color: 'white' },
        // show ticks only at the level boundaries
        afterBuildTicks: scale => {
          scale.ticks = [0, 50, 100, 150, 200, 300, 500].map(v => ({ value: v }));
        }
      }
    }
  },
  plugins: [aqiBands]
});

async function loadHistory() {
  try {
    const res = await fetch('/api/history/?range=' + historyRange);
    if (!res.ok) throw new Error('history request failed');
    const points = await res.json();

    historyTimes = points.map(p =>
      new Date(p.time).toLocaleString([], { weekday: 'short', hour: '2-digit', minute: '2-digit' }));
    historyChart.data.labels = points.map((p, i) => i);
    historyChart.data.datasets[0].data = points.map(p => p.aqi);
    historyChart.update();
  } catch (e) {
    console.warn('Could not load history:', e);
  }
}

function setRange(range) {
  historyRange = range;
  document.getElementById('range-24h').classList.toggle('active', range === '24h');
  document.getElementById('range-7d').classList.toggle('active', range === '7d');
  loadHistory();
}

document.getElementById('range-24h').addEventListener('click', () => setRange('24h'));
document.getElementById('range-7d').addEventListener('click', () => setRange('7d'));

loadHistory();
setInterval(loadHistory, 5 * 60 * 1000);   // refresh every 5 minutes