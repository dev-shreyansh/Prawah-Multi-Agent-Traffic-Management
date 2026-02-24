<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PRAWAH - Real-Time Traffic Monitoring</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {
            --bg-color: #1a1a2e;
            --card-color: #16213e;
            --primary-text: #e94560;
            --secondary-text: #f0f0f0;
            --border-color: #0f3460;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg-color);
            color: var(--secondary-text);
            margin: 0;
            padding: 20px;
        }

        .header {
            text-align: center;
            margin-bottom: 30px;
        }

        .header h1 {
            color: var(--primary-text);
            font-size: 2.5em;
            margin-bottom: 5px;
        }

        .header p {
            font-size: 1.1em;
            opacity: 0.8;
        }
        
        .dashboard-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }

        .metric-card {
            background-color: var(--card-color);
            border: 1px solid var(--border-color);
            border-radius: 10px;
            padding: 25px;
            display: flex;
            flex-direction: column;
            align-items: center;
            text-align: center;
            transition: transform 0.2s ease-in-out;
        }
        
        .metric-card:hover {
            transform: translateY(-5px);
        }
        
        .metric-card .icon {
            font-size: 2.5em;
            margin-bottom: 15px;
        }
        
        .metric-card h3 {
            margin: 0 0 10px 0;
            font-size: 1.2em;
            opacity: 0.9;
        }
        
        .metric-card .value {
            font-size: 2.8em;
            font-weight: 700;
            color: var(--primary-text);
        }

        .chart-container {
            background-color: var(--card-color);
            border: 1px solid var(--border-color);
            border-radius: 10px;
            padding: 20px;
        }
    </style>
</head>
<body>

    <div class="header">
        <h1>PRAWAH 🚦</h1>
        <p>Real-Time Traffic Monitoring Dashboard (Bhubaneswar Corridor)</p>
    </div>

    <div class="dashboard-grid">
        <div class="metric-card">
            <div class="icon">⏱️</div>
            <h3>Avg. Wait Time</h3>
            <div class="value"><span id="avg-wait-time">78</span>s</div>
        </div>
        <div class="metric-card">
            <div class="icon">🚗</div>
            <h3>Avg. Queue Length</h3>
            <div class="value"><span id="avg-queue-length">13</span></div>
        </div>
        <div class="metric-card">
            <div class="icon">🌐</div>
            <h3>Active Intersections</h3>
            <div class="value"><span id="active-intersections">12</span></div>
        </div>
        <div class="metric-card">
            <div class="icon">🚨</div>
            <h3>Emergency Alerts</h3>
            <div class="value"><span id="emergency-alerts">0</span></div>
        </div>
    </div>

    <div class="chart-container">
        <canvas id="traffic-flow-chart"></canvas>
    </div>

    <script>
        // --- Get DOM Elements ---
        const avgWaitTimeEl = document.getElementById('avg-wait-time');
        const avgQueueLengthEl = document.getElementById('avg-queue-length');
        const emergencyAlertsEl = document.getElementById('emergency-alerts');
        const activeIntersectionsEl = document.getElementById('active-intersections');
        const ctx = document.getElementById('traffic-flow-chart').getContext('2d');

        // --- Chart.js Configuration ---
        const trafficChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [], // Timestamps
                datasets: [{
                    label: 'Average Wait Time (s)',
                    data: [], // Wait time data
                    borderColor: '#e94560',
                    backgroundColor: 'rgba(233, 69, 96, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4
                }]
            },
            options: {
                scales: {
                    y: { beginAtZero: true, suggestedMax: 150 },
                },
                responsive: true,
                maintainAspectRatio: false
            }
        });

        // --- Data Simulation ---
        function updateDashboard() {
            // Simulate fetching data from a backend API
            // In a real app, this would be an actual fetch() call to your API Gateway
            
            // Simulate wait time fluctuations
            const newWaitTime = (parseFloat(avgWaitTimeEl.textContent) + (Math.random() - 0.5) * 10).toFixed(0);
            avgWaitTimeEl.textContent = Math.max(20, newWaitTime); // Keep it above 20
            
            // Simulate queue length fluctuations
            const newQueueLength = (parseFloat(avgQueueLengthEl.textContent) + (Math.random() - 0.5) * 4).toFixed(0);
            avgQueueLengthEl.textContent = Math.max(5, newQueueLength);
            
            // Randomly trigger an emergency alert for demo purposes
            if (Math.random() > 0.95) {
                emergencyAlertsEl.textContent = "1";
                emergencyAlertsEl.style.color = "yellow";
            } else if (emergencyAlertsEl.textContent === "1") {
                emergencyAlertsEl.textContent = "0";
                emergencyAlertsEl.style.color = "var(--primary-text)";
            }
            
            // Update the chart
            const now = new Date();
            const timeLabel = `${now.getHours()}:${now.getMinutes()}:${now.getSeconds()}`;
            
            trafficChart.data.labels.push(timeLabel);
            trafficChart.data.datasets[0].data.push(avgWaitTimeEl.textContent);
            
            // Keep the chart from getting too crowded
            if (trafficChart.data.labels.length > 20) {
                trafficChart.data.labels.shift();
                trafficChart.data.datasets[0].data.shift();
            }
            
            trafficChart.update();
        }
        
        // --- Initial Load & Interval ---
        document.addEventListener('DOMContentLoaded', () => {
            // Set initial data for the chart
            for(let i = 10; i > 0; i--) {
                const d = new Date(Date.now() - i * 3000);
                trafficChart.data.labels.push(`${d.getHours()}:${d.getMinutes()}:${d.getSeconds()}`);
                trafficChart.data.datasets[0].data.push(Math.floor(Math.random() * (90 - 60 + 1)) + 60);
            }
            trafficChart.update();

            // Update the dashboard every 3 seconds
            setInterval(updateDashboard, 3000);
        });
    </script>
</body>
</html>