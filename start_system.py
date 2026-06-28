import subprocess
import threading
import time
import re
import os
import sys
import atexit

# Get absolute paths
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
MUSIC_DIR = os.path.join(ROOT_DIR, "music-server")
BOT_DIR = os.path.join(ROOT_DIR, "highrise-bot")
ENV_PATH = os.path.join(BOT_DIR, ".env")
CLOUDFLARED_PATH = os.path.join(ROOT_DIR, "cloudflared.exe")

bot_process = None
server_process = None
bot_lock = threading.Lock()

# On Windows, this flag spawns a new completely separate terminal window
CREATION_FLAGS = subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0

def cleanup():
    """Kill all detached child windows when the main script closes."""
    print("\n🛑 Shutting down system safely. Closing all terminals...")
    if bot_process and bot_process.poll() is None:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(bot_process.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except:
            pass
    if server_process and server_process.poll() is None:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(server_process.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except:
            pass

atexit.register(cleanup)

def run_music_server():
    """Watchdog for the Node.js Music Server"""
    global server_process
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    while True:
        print("🎵 [Music Server] Spawning in a new terminal window...")
        try:
            server_process = subprocess.Popen([npm_cmd, "start"], cwd=MUSIC_DIR, creationflags=CREATION_FLAGS)
            server_process.wait()
        except Exception as e:
            print(f"❌ [Music Server] Failed to start: {e}")
        
        print("⚠️ [Music Server] Terminal closed or crashed! Restarting in 3 seconds...")
        time.sleep(3)

def start_or_restart_bot():
    """Starts or restarts the bot explicitly (e.g., when a new URL is generated)"""
    global bot_process
    with bot_lock:
        if bot_process is not None and bot_process.poll() is None:
            print("🔄 [Bot] URL changed! Restarting bot terminal to apply new URL...")
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(bot_process.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                bot_process.wait(timeout=5)
            except Exception:
                pass
            time.sleep(1)
        else:
            print("🤖 [Bot] Spawning in a new terminal window...")
        
        bot_process = subprocess.Popen([sys.executable, "main.py"], cwd=BOT_DIR, creationflags=CREATION_FLAGS)

def run_bot_watchdog():
    """Watchdog for the Python Highrise Bot to catch unexpected crashes"""
    global bot_process
    while True:
        with bot_lock:
            proc = bot_process
        
        if proc is not None:
            proc.wait() # Wait until the bot terminal is closed
            
            with bot_lock:
                if bot_process == proc:
                    print("⚠️ [Bot] Terminal closed or crashed unexpectedly! Restarting in 3 seconds...")
                    time.sleep(3)
                    bot_process = subprocess.Popen([sys.executable, "main.py"], cwd=BOT_DIR, creationflags=CREATION_FLAGS)
        else:
            time.sleep(1)

def update_env(new_url):
    try:
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Replace the MUSIC_SERVER_URL line
        content = re.sub(r'MUSIC_SERVER_URL=.*', f'MUSIC_SERVER_URL={new_url}', content)
        
        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"✅ [Env] Updated MUSIC_SERVER_URL to {new_url}")
    except Exception as e:
        print(f"❌ [Env] Error updating .env file: {e}")

def run_tunnel():
    """Watchdog for the Cloudflare Tunnel"""
    current_url = None
    while True:
        print("🌐 [Tunnel] Starting Cloudflare Quick Tunnel...")
        if not os.path.exists(CLOUDFLARED_PATH):
            print(f"❌ [Tunnel] cloudflared.exe not found at {CLOUDFLARED_PATH}.")
            time.sleep(10)
            continue

        process = subprocess.Popen(
            [CLOUDFLARED_PATH, "tunnel", "--url", "http://localhost:3000"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            cwd=ROOT_DIR
        )
        
        for line in process.stdout:
            print(f"[Tunnel] {line}", end="")
            
            # Look for the generated .trycloudflare.com URL
            match = re.search(r'(https://[a-zA-Z0-9-]+\.trycloudflare\.com)', line)
            if match:
                new_url = match.group(1)
                # If the URL is new (or tunnel just started), update and restart bot
                if new_url != current_url:
                    current_url = new_url
                    print(f"\n==================================================")
                    print(f"🎉 SUCCESS! Global URL acquired: {current_url}")
                    print(f"==================================================\n")
                    
                    update_env(current_url)
                    start_or_restart_bot()
        
        process.wait()
        print("⚠️ [Tunnel] Crashed or stopped! Restarting in 3 seconds...")
        current_url = None # Reset so we trigger bot restart if it gets a new URL next time
        time.sleep(3)

if __name__ == "__main__":
    print("🚀 Starting Highrise Music System Automator with Separated Terminals...\n")
    
    # 1. Start music server watchdog in background (spawns new terminal)
    server_thread = threading.Thread(target=run_music_server)
    server_thread.daemon = True
    server_thread.start()

    # 2. Start bot watchdog in background (will spawn new terminal when ready)
    bot_watchdog_thread = threading.Thread(target=run_bot_watchdog)
    bot_watchdog_thread.daemon = True
    bot_watchdog_thread.start()

    time.sleep(3) 
    
    # 3. Start tunnel watchdog (blocks main thread in this central terminal)
    try:
        run_tunnel()
    except KeyboardInterrupt:
        sys.exit(0)
