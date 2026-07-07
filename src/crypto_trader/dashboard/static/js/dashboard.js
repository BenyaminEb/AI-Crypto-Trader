/* Dashboard JS — auto-refresh, WebSocket connect, Chart.js helpers */

(function() {
    'use strict';

    // ── Status bar auto-refresh ───────────────────────────────────
    async function updateStatusBar() {
        const bar = document.getElementById('status-bar');
        if (!bar) return;
        try {
            const resp = await fetch('/api/status');
            const data = await resp.json();
            const healthy = data.healthy ? '✅' : '❌';
            bar.innerHTML = `
                <span>${healthy} ${data.environment.toUpperCase()}</span>
                <span style="margin-left:1rem">⏱ ${Math.round(data.uptime_seconds)}s</span>
                <span style="margin-left:1rem">📡 ${data.total_ticks} ticks</span>
                <span style="margin-left:1rem">💹 ${data.signals_generated} signals</span>
                <span style="margin-left:1rem">📊 ${data.trades_executed} trades</span>
            `;
        } catch(e) {
            bar.innerHTML = '⚠️ Connection error';
        }
    }
    updateStatusBar();
    setInterval(updateStatusBar, 2000);

    // ── Generic data loader for pages ─────────────────────────────
    window.loadDashboardData = async function(url, elementId, renderFn) {
        const el = document.getElementById(elementId);
        if (!el) return;
        try {
            const resp = await fetch(url);
            const data = await resp.json();
            el.innerHTML = renderFn(data);
        } catch(e) {
            el.innerHTML = '<span class="health-error">Error loading data</span>';
        }
    };

    // ── Card renderers ────────────────────────────────────────────
    window.renderStatusCard = function(data) {
        return `
            <div class="card-value ${data.running ? 'health-ok' : 'health-error'}">
                ${data.running ? '● Running' : '○ Stopped'}
                ${data.paused ? '(Paused)' : ''}
            </div>
            <div>Environment: ${data.environment.toUpperCase()}</div>
            <div>Symbols: ${data.symbols.join(', ')}</div>
            <div>Exchanges: ${data.exchanges.join(', ')}</div>
            <div>Uptime: ${Math.round(data.uptime_seconds)}s</div>
            <div>Ticks: ${data.total_ticks}</div>
            <div>Signals: ${data.signals_generated}</div>
            <div>Trades: ${data.trades_executed}</div>
        `;
    };

    window.renderHealthCard = function(data) {
        const comps = data.components || {};
        const entries = Object.entries(comps).map(([name, info]) => {
            const status = info?.status === 'healthy' ? '✅' : '❌';
            return `<div>${status} ${name}</div>`;
        }).join('');
        return `
            <div class="card-value ${data.healthy ? 'health-ok' : 'health-error'}">
                ${data.healthy ? '✅ All Healthy' : '❌ Issues Detected'}
            </div>
            ${data.unhealthy?.length ? `<div class="health-error">Unhealthy: ${data.unhealthy.join(', ')}</div>` : ''}
            ${entries || '<div>No components registered</div>'}
        `;
    };

    window.renderPortfolioCard = function(data) {
        return `
            <div class="card-value">${data.total_equity} USDT</div>
            <div>Free: ${data.free_balance}</div>
            <div>Unrealized PnL: ${data.unrealized_pnl}</div>
            <div>Realized PnL: ${data.realized_pnl}</div>
        `;
    };

    window.renderExecutionCard = function(data) {
        return `
            <div class="card-value">${data.order_count} orders</div>
            <div>Filled: ${data.fill_count}</div>
            <div>Open Positions: ${data.open_positions}</div>
            <div>Sessions: ${data.session_count}</div>
        `;
    };

})();
