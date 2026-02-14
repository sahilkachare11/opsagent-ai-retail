from database import SessionLocal, engine, Base
from models import Inventory, Finance, ActivityLog

# 1. Create Tables (Just in case)
Base.metadata.create_all(bind=engine)

def seed():
    db = SessionLocal()
    
    # --- CLEAR EXISTING DATA (Optional - un-comment to reset every time) ---
    # db.query(Inventory).delete()
    # db.query(Finance).delete()
    # db.query(ActivityLog).delete()
    # db.commit()

    print("🌱 Seeding Data...")

    # --- 2. SEED INVENTORY ---
    # We add some healthy items and some "Critical" items to show red bars
    inventory_items = [
        {"item_name": "Milk", "quantity": 8, "restock_threshold": 10},   # CRITICAL (Low Stock)
        {"item_name": "Bread", "quantity": 5, "restock_threshold": 15},  # CRITICAL (Very Low)
        {"item_name": "Eggs", "quantity": 100, "restock_threshold": 20}, # Healthy
        {"item_name": "Rice (kg)", "quantity": 45, "restock_threshold": 10}, # Healthy
        {"item_name": "Coke", "quantity": 2, "restock_threshold": 10},   # CRITICAL
    ]

    for item_data in inventory_items:
        # Check if exists to avoid duplicates
        exists = db.query(Inventory).filter_by(item_name=item_data["item_name"]).first()
        if not exists:
            db.add(Inventory(**item_data))
            print(f"   Added Item: {item_data['item_name']}")

    # --- 3. SEED FINANCE ---
    # We set Cash to 4000 to trigger the "Low Cash" alert (Threshold is 5000)
    cash_entry = db.query(Finance).filter_by(category="Cash").first()
    if not cash_entry:
        db.add(Finance(category="Cash", amount=4000))
        print("   Added Cash: 4000 (Low Funds Scenario)")
    else:
        # Reset to low funds if it already exists
        cash_entry.amount = 4000 
        print("   Reset Cash to 4000")

    # --- 4. SEED LOGS ---
    # Add some fake history so the log isn't empty
    if db.query(ActivityLog).count() == 0:
        db.add(ActivityLog(message="System started", type="INFO"))
        db.add(ActivityLog(message="Detected low stock: Milk", type="RISK"))

    db.commit()
    db.close()
    print("✅ Seeding Complete! Run the backend now.")

if __name__ == "__main__":
    seed()