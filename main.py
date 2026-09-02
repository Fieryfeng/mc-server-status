import os
import json
import threading
import asyncio
import socket
import socks
from http.server import HTTPServer, BaseHTTPRequestHandler
from mcstatus import JavaServer
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")
SERVER_IP = os.environ.get("SERVER_IP", "100.x.x.x:25565")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOCATIONS_FILE = os.path.join(BASE_DIR, "locations.json")

# --- SMART TAILSCALE ROUTER ---
# This intercepts connections and ONLY routes Tailscale IPs through the SOCKS5 proxy.
# This prevents Telegram's HTTP traffic from getting corrupted by the proxy.
class TailscaleRoutingSocket(socks.socksocket):
    def connect(self, address):
        self._apply_proxy(address)
        return super().connect(address)

    def connect_ex(self, address):
        self._apply_proxy(address)
        return super().connect_ex(address)
        
    def _apply_proxy(self, address):
        if isinstance(address, tuple) and len(address) >= 2:
            host = address[0]
            # If the IP starts with 100 (Tailscale IP), route it through Tailscale SOCKS5
            if isinstance(host, str) and host.startswith("100."):
                self.set_proxy(socks.SOCKS5, "127.0.0.1", 1055)

# Replace default Python socket with our Smart Router
socket.socket = TailscaleRoutingSocket


# --- DUMMY HTTP SERVER (Keeps Render Free Tier Active) ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

    def log_message(self, format, *args):
        return  # Silence HTTP server logs

def start_dummy_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

def load_locations():
    if not os.path.exists(LOCATIONS_FILE):
        raise FileNotFoundError(f"File not found at: {LOCATIONS_FILE}")
    
    # utf-8-sig automatically strips Windows BOM headers
    with open(LOCATIONS_FILE, "r", encoding="utf-8-sig") as f:
        content = f.read().strip()
        if not content:
            raise ValueError("locations.json is completely empty (0 bytes).")
        return json.loads(content)

# --- MINECRAFT STATUS CHECKER (Sync version, routed by our Smart Router) ---
def get_server_status_sync():
    try:
        # Notice we removed the proxy= arg. The Smart Router handles it automatically!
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
        print(f"Error querying Minecraft server: {e}")
        return "🔴 **Server is OFFLINE**"


# --- TELEGRAM COMMAND HANDLER ---
async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # We run the check in a background thread so it doesn't freeze the Telegram bot
    msg = await asyncio.to_thread(get_server_status_sync)
    await update.message.reply_text(msg, parse_mode="Markdown")

async def coords_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        locations = load_locations()
        if not locations:
            await update.message.reply_text("📍 locations.json was read, but contains no entries ({})!")
            return
        
        msg = "📍 Minecraft World Coordinates\n\n"
        for name, data in locations.items():
            dim = data.get("dim", "Overworld")
            dim_emoji = "🌍" if dim.lower() == "overworld" else ("🔥" if dim.lower() == "nether" else "🌌")
            msg += f"{dim_emoji} {name} ({dim})\n"
            msg += f"   X: {data.get('x', 0)} | Y: {data.get('y', 0)} | Z: {data.get('z', 0)}\n\n"
        
        await update.message.reply_text(msg)

    except Exception as e:
        # Returns the exact Python error directly into your Telegram chat
        await update.message.reply_text(f"❌ Failed to load coordinates:\n{type(e).__name__}: {str(e)}")
        
def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable missing.")

    # Start health check web server in a background thread
    threading.Thread(target=start_dummy_server, daemon=True).start()
    
    # Initialize Telegram Application
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("coords", coords_command))
    
    print("Bot starting polling on Render...")
    app.run_polling()

if __name__ == "__main__":
    main()
