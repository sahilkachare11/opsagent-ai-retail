from fastapi import FastAPI, WebSocket, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from database import SessionLocal, engine, Base
from models import Inventory, Finance, ActivityLog
import json
import asyncio

# Create Tables
Base.metadata.create_all(bind=engine)

app = FastAPI()

# Allow React Frontend to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins (Crucial for Hackathons)
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],
)

# Database Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- BUSINESS LOGIC ENGINE ---
def calculate_reorder_qty(avg_per_day: float, stock: int, sales_increase_pct: float = 0):
    """Calculate reorder quantity based on 7-day future demand with sales increase"""
    adjusted_demand = avg_per_day * (1 + sales_increase_pct / 100)
    future_demand = adjusted_demand * 7
    reorder_qty = future_demand - stock
    return max(0, reorder_qty)

def calculate_cash_flow(db: Session, sales_increase_pct: float = 0):
    """Calculate cash flow metrics with sales increase adjustment"""
    # Get total sales
    sales_entries = db.query(Finance).filter(Finance.category == "Sales").all()
    base_sales = sum(entry.amount for entry in sales_entries) if sales_entries else 0

    # Adjust sales based on increase percentage
    total_sales = base_sales * (1 + sales_increase_pct / 100)

    # Get total expenses
    expense_entries = db.query(Finance).filter(Finance.category == "Expenses").all()
    total_expenses = sum(entry.amount for entry in expense_entries) if expense_entries else 0

    # Get receivables (Pending payments)
    receivables_entries = db.query(Finance).filter(
        (Finance.category == "Receivables") | (Finance.category == "Pending")
    ).all()
    receivables = sum(entry.amount for entry in receivables_entries) if receivables_entries else 0

    # Calculate net cash
    net_cash = total_sales + receivables - total_expenses

    return {
        "total_sales": total_sales,
        "total_expenses": total_expenses,
        "receivables": receivables,
        "net_cash": net_cash
    }

def calculate_health(db: Session, sales_increase_pct: float = 0):
    score = 100

    # Logic 1: Inventory Check (-15 points per low item with adjusted demand)
    inventory_items = db.query(Inventory).all()
    low_stock_count = 0
    for item in inventory_items:
        if item.daily_usage_rate > 0:
            adjusted_demand = item.daily_usage_rate * (1 + sales_increase_pct / 100)
            days_left = item.quantity / adjusted_demand
            if days_left < 2:
                low_stock_count += 1

    score -= (low_stock_count * 15)

    # Logic 2: Net Cash Check (-25 points if net_cash < 5000)
    cash_flow = calculate_cash_flow(db, sales_increase_pct)
    if cash_flow["net_cash"] < 5000:
        score -= 25

    return max(0, score) # Score cannot be negative

def generate_dynamic_actions(db: Session, sales_increase_pct: float = 0):
    """Generate dynamic action list based on business rules with sales increase"""
    actions = []

    # Rule 1: Check inventory items with days_left < 2 (adjusted for sales increase)
    inventory_items = db.query(Inventory).all()
    for item in inventory_items:
        if item.daily_usage_rate > 0:
            adjusted_demand = item.daily_usage_rate * (1 + sales_increase_pct / 100)
            days_left = item.quantity / adjusted_demand
            if days_left < 2:
                actions.append({
                    "task": f"Reorder {item.item_name}",
                    "priority": "Critical",
                    "impact": f"Only {days_left:.1f} days of stock remaining"
                })

    # Rule 2: Check for overdue invoices
    overdue_invoices = db.query(Finance).filter(Finance.category == "Overdue").all()
    for invoice in overdue_invoices:
        actions.append({
            "task": f"Follow up invoice #{invoice.id}",
            "priority": "High",
            "impact": f"Overdue payment: ${invoice.amount}"
        })

    # Rule 3: Check if net_cash < 0
    cash_flow = calculate_cash_flow(db, sales_increase_pct)
    if cash_flow["net_cash"] < 0:
        actions.append({
            "task": "Reduce expenses or collect payments",
            "priority": "Critical",
            "impact": f"Negative cash flow: ${cash_flow['net_cash']}"
        })

    return actions

# --- API ENDPOINTS ---
@app.get("/api/dashboard-stats")
def get_stats(db: Session = Depends(get_db), sales_increase_pct: float = 0):
    health = calculate_health(db, sales_increase_pct)

    # Generate dynamic actions based on business rules
    actions = generate_dynamic_actions(db, sales_increase_pct)

    # Create dummy cash entry if missing
    cash = db.query(Finance).filter(Finance.category == "Cash").first()
    if not cash:
        cash = Finance(category="Cash", amount=10000)
        db.add(cash)
        db.commit()

    # Get inventory with reorder_qty and predicted stock
    inventory_items = db.query(Inventory).all()
    inventory_with_reorder = []
    for item in inventory_items:
        reorder_qty = calculate_reorder_qty(item.daily_usage_rate, item.quantity, sales_increase_pct)

        # Calculate predicted stock after 7 days
        adjusted_demand = item.daily_usage_rate * (1 + sales_increase_pct / 100)
        predicted_stock_7_days = item.quantity - (adjusted_demand * 7)

        inventory_with_reorder.append({
            "id": item.id,
            "item_name": item.item_name,
            "quantity": item.quantity,
            "daily_usage_rate": item.daily_usage_rate,
            "restock_threshold": item.restock_threshold,
            "reorder_qty": reorder_qty,
            "predicted_stock_7_days": predicted_stock_7_days
        })

    # Calculate cash flow metrics
    cash_flow = calculate_cash_flow(db, sales_increase_pct)

    return {
        "health_score": health,
        "actions": actions,
        "inventory": inventory_with_reorder,
        "cash": cash,
        "total_sales": cash_flow["total_sales"],
        "total_expenses": cash_flow["total_expenses"],
        "receivables": cash_flow["receivables"],
        "net_cash": cash_flow["net_cash"]
    }

# --- REAL-TIME WEBSOCKET LAYER ---
clients = []

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    clients.append(websocket)
    try:
        while True:
            await websocket.receive_text() # Keep connection alive
    except:
        clients.remove(websocket)

# Helper to broadcast updates to the frontend
async def broadcast():
    for client in clients:
        try:
            await client.send_json({"type": "REFRESH"})
        except:
            pass

# Internal endpoint for the Bot to trigger a refresh
@app.post("/api/trigger-update")
async def trigger_update():
    await broadcast()
    return {"status": "ok"}

# --- CHAT BOT ENDPOINT ---
def generate_chat_response(message: str, db: Session):
    """Simple rule-based chat bot"""
    message_lower = message.lower()

    # Get current stats
    health = calculate_health(db)
    cash_flow = calculate_cash_flow(db)
    actions = generate_dynamic_actions(db)
    inventory_items = db.query(Inventory).all()

    # Rule 1: Health status query
    if any(word in message_lower for word in ["health", "status", "how are we", "doing"]):
        if health < 40:
            return f"⚠️ Business health is CRITICAL at {health}/100. We have {len(actions)} urgent actions needed. Immediate attention required!"
        elif health < 70:
            return f"⚡ Business health is at WARNING level: {health}/100. {len(actions)} items need attention. Let's address them soon."
        else:
            return f"✅ Business is STABLE! Health score: {health}/100. Everything looks good. Keep up the great work!"

    # Rule 2: Inventory/stock queries
    elif any(word in message_lower for word in ["inventory", "stock", "reorder", "items"]):
        low_stock = [item for item in inventory_items if item.quantity < item.restock_threshold]
        if low_stock:
            items_list = ", ".join([item.item_name for item in low_stock[:3]])
            return f"📦 We have {len(low_stock)} items with low stock: {items_list}. I recommend ordering immediately to avoid stockouts."
        else:
            return f"📦 All {len(inventory_items)} inventory items are well-stocked! No immediate reorder needed."

    # Rule 3: Cash/money queries
    elif any(word in message_lower for word in ["cash", "money", "profit", "sales", "revenue"]):
        profit = cash_flow["total_sales"] - cash_flow["total_expenses"]
        if cash_flow["net_cash"] < 0:
            return f"💰 ALERT: Negative cash flow! Net cash: ${cash_flow['net_cash']:,.2f}. Sales: ${cash_flow['total_sales']:,.2f}, Expenses: ${cash_flow['total_expenses']:,.2f}. We need to reduce costs or collect payments urgently."
        elif profit > 0:
            return f"💰 Good news! Projected profit: ${profit:,.2f}. Net cash: ${cash_flow['net_cash']:,.2f}. Sales are strong at ${cash_flow['total_sales']:,.2f}."
        else:
            return f"💰 Break-even situation. Sales: ${cash_flow['total_sales']:,.2f}, Expenses: ${cash_flow['total_expenses']:,.2f}. Let's focus on increasing revenue."

    # Rule 4: Actions/priorities queries
    elif any(word in message_lower for word in ["action", "priority", "urgent", "task", "todo"]):
        if len(actions) == 0:
            return "✅ No urgent actions at the moment! All systems are running smoothly."
        else:
            critical = [a for a in actions if a["priority"] == "Critical"]
            high = [a for a in actions if a["priority"] == "High"]
            response = f"📋 You have {len(actions)} action(s): {len(critical)} critical, {len(high)} high priority.\n\n"
            for i, action in enumerate(actions[:3], 1):
                response += f"{i}. [{action['priority']}] {action['task']}\n"
            return response

    # Rule 5: Specific item queries
    elif any(word in message_lower for word in ["milk", "bread", "eggs", "rice", "coke"]):
        for item in inventory_items:
            if item.item_name.lower() in message_lower:
                days_left = item.quantity / item.daily_usage_rate if item.daily_usage_rate > 0 else 999
                status = "CRITICAL" if days_left < 2 else "OK"
                return f"📊 {item.item_name}: {item.quantity} units in stock. Daily usage: {item.daily_usage_rate}. Days remaining: {days_left:.1f}. Status: {status}."
        return "I couldn't find that specific item in inventory. Try asking about 'inventory' to see all items."

    # Default response
    else:
        return f"🤖 I can help you with:\n• Business health status\n• Inventory and stock levels\n• Cash flow and profit\n• Priority actions\n\nTry asking: 'How's our health?' or 'What needs attention?'"

@app.post("/api/chat")
def chat_endpoint(message: dict, db: Session = Depends(get_db)):
    """Chat endpoint for simple rule-based AI"""
    user_message = message.get("message", "")

    if not user_message:
        return {"response": "Please provide a message."}

    response = generate_chat_response(user_message, db)

    return {"response": response}