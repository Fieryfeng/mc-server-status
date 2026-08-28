import os
import asyncio
from mcstatus import JavaServer
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = os.environ.get("7802924512:AAG1gX9_IlBcn3ksrGND-Puogvd10qI9Ik8")
CHAT_ID = os.environ.get("-5538952554")
SERVER_IP = os.environ.get("SERVER_IP", "100.64.0.67:25565")  # Tailscale IP of your host PC

def get_server_status():
    try:
        server = JavaServer.lookup(SERVER_IP)
        status = server.status()
        players_online = status.players.online
        max_players = status.players.max
        
        player_list = []
        if status.players.sample:
            player_list = [player.name for player in status.players.sample]
        
        players_str = ", ".join(player_list) if player_list else "None"
        
        return (
            f"🟢 **Server is ONLINE**\n\n"
            f"👥 **Players:** {players_online}/{max_players}\n"
            f"📜 **Online List:** {players_str}\n"
            f"⚡ **Latency:** {round(status.latency, 2)} ms"
        )
    except Exception:
        return "🔴 **Server is OFFLINE**"

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = get_server_status()
    await update.message.reply_text(msg, parse_mode="Markdown")

def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable missing.")
        
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("status", status_command))
    
    print("Bot started successfully on Render.")
    app.run_polling()

if __name__ == "__main__":
    main()