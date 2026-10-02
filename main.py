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


# --- CLEAN DUMMY HTTP SERVER (Uses Standard Sockets) ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

    def log_message(self, format, *args):
        return  # Suppress HTTP access logs in console

def start_dummy_server():
    port = int(os.environ.get("PORT", 8080))
    # Standard HTTPServer without SOCKS proxy intervention
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    print(f"Health check HTTP server listening on port {port}...")
    server.serve_forever()


# --- ISOLATED TAILSCALE PROXY FOR MCSTATUS ONLY ---
def get_server_status_sync():
    # Save the original system socket
    original_socket = socket.socket
    try:
        # Temporarily enable Tailscale SOCKS5 routing for this lookup only
        class TailscaleRoutingSocket(socks.socksocket):
            def connect(self, address):
                if isinstance(address, tuple) and len(address) >= 2:
                    host = address[0]
                    if isinstance(host, str) and host.startswith("100."):
                        self.set_proxy(socks.SOCKS5, "127.0.0.1", 1055)
                return super().connect(address)

        socket.socket = TailscaleRoutingSocket

        server = JavaServer.lookup(SERVER_IP)
        status = server.status()
        
        players_online = status.players.online
        max_players = status.players.max
        player_list = [player.name for player in status.players.sample] if status.players.sample else []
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
    finally:
        # ALWAYS restore the default system socket
        socket.socket = original_socket


# --- READ-ONLY LOCATION HELPER ---
def load_locations():
    if not os.path.exists(LOCATIONS_FILE):
        raise FileNotFoundError(f"File not found at: {LOCATIONS_FILE}")
    
    with open(LOCATIONS_FILE, "r", encoding="utf-8-sig") as f:
        content = f.read().strip()
        if not content:
            raise ValueError("locations.json is empty.")
        return json.loads(content)


# --- TELEGRAM COMMAND HANDLERS ---
async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = await asyncio.to_thread(get_server_status_sync)
    await update.message.reply_text(msg, parse_mode="Markdown")

async def coords_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        locations = load_locations()
        if not locations:
            await update.message.reply_text("📍 locations.json contains no entries!")
            return
        
        msg = "📍 Minecraft World Coordinates\n\n"
        for name, data in locations.items():
            dim = data.get("dim", "Overworld")
            dim_emoji = "🌍" if dim.lower() == "overworld" else ("🔥" if dim.lower() == "nether" else "🌌")
            msg += f"{dim_emoji} {name} ({dim})\n"
            msg += f"   X: {data.get('x', 0)} | Y: {data.get('y', 0)} | Z: {data.get('z', 0)}\n\n"
        
        await update.message.reply_text(msg)
    except Exception as e:
        await update.message.reply_text(f"❌ Failed to load coordinates:\n{type(e).__name__}: {str(e)}")


def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable missing.")

    # Start dummy web server in background thread
    threading.Thread(target=start_dummy_server, daemon=True).start()
    
    app = Application.builder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("coords", coords_command))
    
    print("Bot starting polling on Render...")
    app.run_polling()

if __name__ == "__main__":
    main()
