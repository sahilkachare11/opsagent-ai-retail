import asyncio
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters
from database import SessionLocal
from models import Inventory
# --- NEW IMPORTS ---
from google import genai
from google.genai import types
import os
import dotenv

dotenv.load_dotenv()

# --- NEW CONFIGURATION ---
client = genai.Client(api_key=os.getenv("GEMINI_KEY"))
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    chat_id = update.effective_chat.id
    
    await context.bot.send_message(chat_id=chat_id, text="🧠 Thinking...")
    
    # 1. AI PARSING (New Syntax)
    prompt = f'''
    You are an inventory assistant. Parse this text: "{user_text}"
    Return ONLY a JSON object. 
    Format: {{"action": "add_stock"|"sell_stock", "item": "item_name", "qty": integer}}
    '''
    
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type='application/json' 
            )
        )
        # Parse result (New SDK returns objects differently)
        import json
        data = json.loads(response.text)
        # Clean the AI response to get pure JSON
        clean_text = response.text.replace('`json', '').replace('`', '').strip()
        data = eval(clean_text) 
        
        # 2. UPDATE DATABASE
        db = SessionLocal()
        item = db.query(Inventory).filter(Inventory.item_name == data['item']).first()
        
        # Create item if it doesn't exist
        if not item:
            item = Inventory(item_name=data['item'], quantity=0)
            db.add(item)
            db.commit()
            db.refresh(item)
            
        # Logic
        if data['action'] == 'add_stock':
            item.quantity += data['qty']
        elif data['action'] == 'sell_stock':
            item.quantity -= data['qty']
            
        db.commit()
        
        # 3. TRIGGER REAL-TIME UPDATE ON DASHBOARD
        try:
            requests.post("http://localhost:8000/api/trigger-update")
        except:
            print("Dashboard offline?")

        final_qty = item.quantity
        db.close()
            
        await context.bot.send_message(chat_id=chat_id, text=f"✅ Done! {data['item']} stock is now {final_qty}.")
        
    except Exception as e:
        await context.bot.send_message(chat_id=chat_id, text=f"❌ I didn't understand that. Error: {str(e)}")

if __name__ == '__main__':
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    print("🤖 OpsAgent Bot is Listening...")
    app.run_polling()