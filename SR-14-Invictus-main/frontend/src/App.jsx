import React, { useEffect, useState, useRef } from 'react';
import { AlertTriangle, TrendingUp, DollarSign, Activity } from 'lucide-react';

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [simulatedSales, setSimulatedSales] = useState(1); // What-If Slider State

  // Ref to hold the WebSocket connection (Fixes Strict Mode issue)
  const ws = useRef(null);

  // 1. Fetch Data Function with sales increase percentage
  const fetchData = async (salesMultiplier = 1) => {
    try {
      // Convert multiplier to percentage (1 = 0%, 2 = 100%, etc.)
      const salesIncreasePct = (salesMultiplier - 1) * 100;
      const res = await fetch(`http://localhost:8000/api/dashboard-stats?sales_increase_pct=${salesIncreasePct}`);
      const json = await res.json();
      setData(json);
    } catch (e) {
      console.error("Backend might be offline.");
    }
  };

  // 2. Refetch data when simulatedSales changes
  useEffect(() => {
    if (data) { // Only update if data is already loaded
      fetchData(simulatedSales);
    }
  }, [simulatedSales]);

  // 3. Setup Real-Time WebSocket
  useEffect(() => {
    fetchData(simulatedSales); // Initial Load

    // Prevent double connections in Strict Mode
    if (ws.current) return;

    console.log("🔌 Connecting to WebSocket...");
    const socket = new WebSocket('ws://localhost:8000/ws');
    ws.current = socket;

    socket.onopen = () => {
        console.log("✅ WebSocket Connected");
    };

    socket.onmessage = (event) => {
        console.log("⚡ Live Update Received");
        fetchData(simulatedSales); // Refresh data instantly with current sales multiplier
    };

    socket.onerror = (error) => {
        console.error("⚠️ WebSocket Error:", error);
    };

    socket.onclose = () => {
        console.log("❌ WebSocket Disconnected");
        ws.current = null;
    };

    // Cleanup function: Close socket when component explicitly unmounts
    return () => {
        if (socket.readyState === 1) { // Only close if open
            socket.close();
        }
        ws.current = null;
    };
  }, []);

  if (!data) return <div className="min-h-screen bg-gray-900 text-white flex items-center justify-center">Connecting to OpsAgent Core...</div>;

  // Health color and status logic
  const getHealthStyle = (score) => {
    if (score < 40) {
      return {
        bgColor: 'bg-red-600 dark:bg-red-700',
        textColor: 'text-white',
        status: 'Critical',
        statusColor: 'text-red-300'
      };
    } else if (score >= 40 && score < 70) {
      return {
        bgColor: 'bg-yellow-500 dark:bg-yellow-600',
        textColor: 'text-gray-900 dark:text-gray-100',
        status: 'Warning',
        statusColor: 'text-yellow-300'
      };
    } else {
      return {
        bgColor: 'bg-green-600 dark:bg-green-700',
        textColor: 'text-white',
        status: 'Stable',
        statusColor: 'text-green-300'
      };
    }
  };

  const healthStyle = getHealthStyle(data.health_score);

  return (
    <div className="bg-gray-900 min-h-screen p-6 text-white font-sans">
      {/* --- HEADER --- */}
      <div className="flex justify-between items-center mb-8 border-b border-gray-700 pb-4">
        <div>
            <h1 className="text-3xl font-bold text-blue-400 flex items-center gap-2">
                <Activity /> OpsAgent Command Center
            </h1>
            <p className="text-gray-400 text-sm mt-1">Autonomous Business Operations</p>
        </div>
        {/* Enhanced Dynamic Health Score Badge */}
        <div className={`px-8 py-4 rounded-lg shadow-md hover:shadow-xl transition-all duration-300 hover:scale-105 ${healthStyle.bgColor} ${healthStyle.textColor}`}>
          <div className="text-sm font-semibold uppercase tracking-wide opacity-90">
            Health Score
          </div>
          <div className="text-3xl font-bold mt-1">
            {data.health_score}
          </div>
          <div className={`text-xs font-medium mt-1 uppercase tracking-wider ${healthStyle.statusColor}`}>
            {healthStyle.status}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        
        {/* --- WIDGET 1: AI ACTION PLAN --- */}
        <div className="bg-gray-800 p-6 rounded-xl border-l-4 border-yellow-400 shadow-lg">
          <h2 className="text-xl font-bold mb-4 flex items-center text-yellow-400">
            <AlertTriangle className="mr-2"/> Priority Actions
          </h2>
          {data.actions.length === 0 ?
            <p className="text-gray-400 italic">All systems nominal. No risks detected.</p> :
            <div className="space-y-3">
              {data.actions.map((action, i) => (
                <div
                  key={i}
                  className={`p-4 bg-gray-700 rounded-lg shadow-md hover:shadow-lg hover:bg-gray-650 transition-all duration-200 cursor-pointer border-l-4 ${
                    action.priority === 'Critical' ? 'border-red-500' :
                    action.priority === 'High' ? 'border-orange-500' :
                    'border-yellow-500'
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <div className={`mt-1 ${
                      action.priority === 'Critical' ? 'text-red-400' :
                      action.priority === 'High' ? 'text-orange-400' :
                      'text-yellow-400'
                    }`}>
                      <AlertTriangle className="w-5 h-5" />
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center justify-between mb-2">
                        <p className="font-bold text-white text-base">{action.task}</p>
                        <span className={`px-2 py-1 rounded-md text-xs font-semibold ${
                          action.priority === 'Critical' ? 'bg-red-600 text-white' :
                          action.priority === 'High' ? 'bg-orange-600 text-white' :
                          'bg-yellow-600 text-gray-900'
                        }`}>
                          {action.priority}
                        </span>
                      </div>
                      <p className="text-sm text-gray-300">{action.impact}</p>
                      <button className="mt-3 px-4 py-2 bg-blue-600 hover:bg-blue-500 rounded-md text-sm font-semibold transition-colors duration-200 shadow-sm">
                        Auto-Execute
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          }
        </div>

        {/* --- WIDGET 2: WHAT-IF SIMULATOR --- */}
        <div className="bg-gray-800 p-6 rounded-xl border-l-4 border-purple-500 shadow-lg">
          <h2 className="text-xl font-bold mb-4 flex items-center text-purple-400">
            <TrendingUp className="mr-2"/> Future Simulator
          </h2>
          <div className="mb-6">
            <label className="block text-gray-400 mb-2">Simulate Sales Surge</label>
            <input 
                type="range" min="1" max="5" step="0.5" 
                value={simulatedSales} 
                onChange={(e) => setSimulatedSales(e.target.value)}
                className="w-full h-2 bg-gray-700 rounded-lg appearance-none cursor-pointer accent-purple-500"
            />
            <div className="flex justify-between mt-2">
                <span className="text-xs text-gray-500">Normal</span>
                <span className="text-xl font-bold text-purple-300">{simulatedSales}x Load</span>
            </div>
          </div>
          
          <div className="p-4 bg-gray-900 rounded-lg text-center">
            <p className="text-gray-400 text-sm uppercase tracking-wide">Projected Stock Life</p>
            {/* Simple Visual Math */}
            <p className="text-4xl font-mono text-red-400 mt-2">
                {(5 / simulatedSales).toFixed(1)} Days
            </p>
            <p className="text-xs text-gray-500 mt-2">Based on current inventory levels</p>
          </div>
        </div>

        {/* --- WIDGET 3: LIVE INVENTORY --- */}
        <div className="bg-gray-800 p-6 rounded-xl border-l-4 border-blue-500 shadow-lg">
           <h2 className="text-xl font-bold mb-4 flex items-center text-blue-400">
             <DollarSign className="mr-2"/> Live Inventory
           </h2>
           <div className="space-y-4">
           {data.inventory.map(item => (
             <div key={item.id} className="p-3 bg-gray-700 rounded-lg">
               <div className="flex justify-between mb-1">
                 <span className="font-medium">{item.item_name}</span>
                 <span className={item.quantity < item.restock_threshold ? "text-red-400 font-bold" : "text-green-400"}>
                    {item.quantity} units
                 </span>
               </div>
               <div className="w-full bg-gray-600 rounded-full h-2.5 mb-2">
                 <div
                    className={`h-2.5 rounded-full transition-all duration-1000 ${item.quantity < item.restock_threshold ? 'bg-red-500' : 'bg-blue-500'}`}
                    style={{width: `${Math.min((item.quantity / 50) * 100, 100)}%`}}
                 ></div>
               </div>
               {/* Reorder Recommendation Badge */}
               {item.reorder_qty && item.reorder_qty > 0 ? (
                 <div className="mt-2 px-3 py-1 bg-red-600 dark:bg-red-700 text-white text-xs font-semibold rounded-md inline-block">
                   Reorder Recommended: {Math.ceil(item.reorder_qty)} units
                 </div>
               ) : (
                 <div className="mt-2 px-3 py-1 bg-green-600 dark:bg-green-700 text-white text-xs font-semibold rounded-md inline-block">
                   Stock Stable
                 </div>
               )}
               {/* Predicted Stock in 7 Days */}
               <div className={`mt-2 text-xs ${item.predicted_stock_7_days < 0 ? 'text-red-400 font-semibold' : 'text-gray-400'}`}>
                 Projected stock in 7 days: {Math.round(item.predicted_stock_7_days)} units
                 {item.predicted_stock_7_days < 0 && (
                   <span className="ml-1">⚠️</span>
                 )}
               </div>
             </div>
           ))}
           {data.inventory.length === 0 && <p className="text-gray-500">Waiting for data...</p>}
           </div>
        </div>

      </div>

      {/* --- PREDICTED WEEKLY PROFIT CARD --- */}
      <div className="mt-6 bg-gray-800 p-6 rounded-lg shadow-md">
        <h2 className="text-xl font-bold mb-4 text-blue-400 flex items-center gap-2">
          <DollarSign className="w-6 h-6" />
          Predicted Weekly Profit
        </h2>
        <div className="flex items-center justify-center">
          <div className={`text-4xl font-bold ${(data.total_sales - data.total_expenses) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
            ₹ {(data.total_sales - data.total_expenses).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
        </div>
        <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4 text-center">
          <div className="bg-gray-700 p-4 rounded-lg">
            <p className="text-gray-400 text-sm uppercase tracking-wide mb-2">Total Sales</p>
            <p className="text-xl font-semibold text-green-300">₹ {data.total_sales.toLocaleString('en-IN')}</p>
          </div>
          <div className="bg-gray-700 p-4 rounded-lg">
            <p className="text-gray-400 text-sm uppercase tracking-wide mb-2">Total Expenses</p>
            <p className="text-xl font-semibold text-red-300">₹ {data.total_expenses.toLocaleString('en-IN')}</p>
          </div>
          <div className="bg-gray-700 p-4 rounded-lg">
            <p className="text-gray-400 text-sm uppercase tracking-wide mb-2">Net Cash Available</p>
            <p className="text-xl font-semibold text-blue-300">₹ {data.net_cash.toLocaleString('en-IN')}</p>
          </div>
        </div>
      </div>
    </div>
  );
}