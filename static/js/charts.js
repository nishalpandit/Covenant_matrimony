/**
 * Covenant Matrimony — Charts Functionality
 * Chart.js integration for analytics
 */

// Load Chart.js from CDN if not already loaded
if (typeof Chart === 'undefined') {
  const script = document.createElement('script');
  script.src = 'https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js';
  document.head.appendChild(script);
}

// Chart.js default configuration
const chartColors = {
  primary: '#1A3A6B',
  primaryLight: '#2B5BA8',
  primaryPale: '#EBF2FF',
  gold: '#C9A84C',
  goldLight: '#F0D080',
  success: '#1A7A4A',
  danger: '#8A1A1A',
  text: '#4A5578',
  border: '#D6E0F5'
};

// Chart instances storage
const chartInstances = {};

/**
 * Render a line chart
 */
function renderLineChart(canvasId, options = {}) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return null;
  
  const {
    labels = [],
    data = [],
    label = 'Values',
    color = chartColors.primary,
    fill = true,
    tension = 0.4
  } = options;
  
  // Destroy existing chart
  if (chartInstances[canvasId]) {
    chartInstances[canvasId].destroy();
  }
  
  const ctx = canvas.getContext('2d');
  
  chartInstances[canvasId] = new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [{
        label: label,
        data: data,
        borderColor: color,
        backgroundColor: fill ? color + '20' : 'transparent',
        fill: fill,
        tension: tension,
        pointBackgroundColor: color,
        pointBorderColor: '#fff',
        pointBorderWidth: 2,
        pointRadius: 4,
        pointHoverRadius: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: true,
          position: 'top',
          labels: {
            usePointStyle: true,
            padding: 20,
            font: {
              family: "'DM Sans', sans-serif",
              size: 12
            },
            color: chartColors.text
          }
        },
        tooltip: {
          backgroundColor: chartColors.primary,
          titleFont: {
            family: "'DM Sans', sans-serif",
            size: 14
          },
          bodyFont: {
            family: "'DM Sans', sans-serif",
            size: 13
          },
          padding: 12,
          cornerRadius: 8
        }
      },
      scales: {
        x: {
          grid: {
            display: false
          },
          ticks: {
            font: {
              family: "'DM Sans', sans-serif",
              size: 11
            },
            color: chartColors.text
          }
        },
        y: {
          beginAtZero: true,
          grid: {
            color: chartColors.border
          },
          ticks: {
            font: {
              family: "'DM Sans', sans-serif",
              size: 11
            },
            color: chartColors.text
          }
        }
      }
    }
  });
  
  return chartInstances[canvasId];
}

/**
 * Render a bar chart
 */
function renderBarChart(canvasId, options = {}) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return null;
  
  const {
    labels = [],
    datasets = [],
    horizontal = false
  } = options;
  
  // Destroy existing chart
  if (chartInstances[canvasId]) {
    chartInstances[canvasId].destroy();
  }
  
  const ctx = canvas.getContext('2d');
  
  // Default dataset styling
  const styledDatasets = datasets.map((ds, index) => ({
    label: ds.label || `Series ${index + 1}`,
    data: ds.data || [],
    backgroundColor: ds.color || chartColors.primary,
    borderColor: ds.color || chartColors.primary,
    borderWidth: 0,
    borderRadius: 6,
    barThickness: ds.barThickness || 32
  }));
  
  chartInstances[canvasId] = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: styledDatasets
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      indexAxis: horizontal ? 'y' : 'x',
      plugins: {
        legend: {
          display: datasets.length > 1,
          position: 'top',
          labels: {
            usePointStyle: true,
            padding: 20,
            font: {
              family: "'DM Sans', sans-serif",
              size: 12
            },
            color: chartColors.text
          }
        },
        tooltip: {
          backgroundColor: chartColors.primary,
          titleFont: {
            family: "'DM Sans', sans-serif",
            size: 14
          },
          bodyFont: {
            family: "'DM Sans', sans-serif",
            size: 13
          },
          padding: 12,
          cornerRadius: 8
        }
      },
      scales: {
        x: {
          grid: {
            display: horizontal
          },
          ticks: {
            font: {
              family: "'DM Sans', sans-serif",
              size: 11
            },
            color: chartColors.text
          }
        },
        y: {
          beginAtZero: true,
          grid: {
            color: chartColors.border
          },
          ticks: {
            font: {
              family: "'DM Sans', sans-serif",
              size: 11
            },
            color: chartColors.text
          }
        }
      }
    }
  });
  
  return chartInstances[canvasId];
}

/**
 * Render a doughnut/pie chart
 */
function renderDoughnutChart(canvasId, options = {}) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return null;
  
  const {
    labels = [],
    data = [],
    colors = [chartColors.primary, chartColors.gold, chartColors.success, chartColors.danger],
    cutout = '60%'
  } = options;
  
  // Destroy existing chart
  if (chartInstances[canvasId]) {
    chartInstances[canvasId].destroy();
  }
  
  const ctx = canvas.getContext('2d');
  
  chartInstances[canvasId] = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: labels,
      datasets: [{
        data: data,
        backgroundColor: colors,
        borderWidth: 0,
        hoverOffset: 8
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: cutout,
      plugins: {
        legend: {
          display: true,
          position: 'right',
          labels: {
            usePointStyle: true,
            padding: 16,
            font: {
              family: "'DM Sans', sans-serif",
              size: 12
            },
            color: chartColors.text
          }
        },
        tooltip: {
          backgroundColor: chartColors.primary,
          titleFont: {
            family: "'DM Sans', sans-serif",
            size: 14
          },
          bodyFont: {
            family: "'DM Sans', sans-serif",
            size: 13
          },
          padding: 12,
          cornerRadius: 8
        }
      }
    }
  });
  
  return chartInstances[canvasId];
}

/**
 * Update chart data
 */
function updateChart(canvasId, newData, newLabels = null) {
  if (!chartInstances[canvasId]) return;
  
  const chart = chartInstances[canvasId];
  
  if (newLabels) {
    chart.data.labels = newLabels;
  }
  
  if (Array.isArray(newData[0])) {
    // Multiple datasets
    newData.forEach((ds, i) => {
      if (chart.data.datasets[i]) {
        chart.data.datasets[i].data = ds;
      }
    });
  } else {
    // Single dataset
    chart.data.datasets[0].data = newData;
  }
  
  chart.update();
}

/**
 * Destroy a chart
 */
function destroyChart(canvasId) {
  if (chartInstances[canvasId]) {
    chartInstances[canvasId].destroy();
    delete chartInstances[canvasId];
  }
}

/**
 * Render sample charts for dashboard
 */
function initDashboardCharts() {
  // Monthly Registrations Line Chart
  const regChart = document.getElementById('registrationsChart');
  if (regChart) {
    renderLineChart('registrationsChart', {
      labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
      data: [45, 52, 38, 65, 72, 58],
      label: 'Registrations',
      color: chartColors.primary
    });
  }
  
  // Matches Bar Chart
  const matchesChart = document.getElementById('matchesChart');
  if (matchesChart) {
    renderBarChart('matchesChart', {
      labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
      datasets: [{
        label: 'Matches',
        data: [12, 18, 15, 22, 28, 24],
        color: chartColors.gold
      }]
    });
  }
  
  // Conversion Funnel Doughnut
  const funnelChart = document.getElementById('funnelChart');
  if (funnelChart) {
    renderDoughnutChart('funnelChart', {
      labels: ['Registered', 'Verified', 'Matched', 'Married'],
      data: [2840, 1820, 485, 127],
      colors: [chartColors.primaryLight, chartColors.primary, chartColors.gold, chartColors.success]
    });
  }
}

// Initialize charts when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
  // Wait for Chart.js to load
  const waitForChart = setInterval(() => {
    if (typeof Chart !== 'undefined') {
      clearInterval(waitForChart);
      initDashboardCharts();
    }
  }, 100);
  
  // Timeout after 5 seconds
  setTimeout(() => clearInterval(waitForChart), 5000);
});