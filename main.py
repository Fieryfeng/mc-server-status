import os
import threading
import socks
import socket
from http.server import HTTPServer, BaseHTTPRequestHandler

# --- CRITICAL: FORCE PYTHON TRAFFIC THROUGH TAILSCALE SOCKS5 ---
socks.set_default_proxy(socks.SOCKS5, "127.0.0.1", 1055)
socket.socket = socks.socksocket

# --- REST OF YOUR CODE BELOW ---
from mcstatus import JavaServer
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")
SERVER_IP = os.environ.get("SERVER_IP", "100.x.x.x:25565")

class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

def start_dummy_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

def get_server_status():
    try:
        # Queries the MC server over Tailscale proxy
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
    except Exception as e:
        print(f"Error querying server: {e}")
        return "🔴 **Server is OFFLINE**"

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = get_server_status()
    await update.message.reply_text(msg, parse_mode="Markdown")

def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable missing.")

    threading.Thread(target=start_dummy_server, daemon=True).start()
    
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("status", status_command))
    
    print("Bot started successfully on Render Web Service.")
    app.run_polling()

if __name__ == "__main__":
    main()
