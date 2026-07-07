import os
import re
import sys
import time
import ping3
import base64
import aiohttp
import asyncio
import hashlib
import requests
from datetime import timedelta, datetime
from urllib.parse import unquote, urlparse, parse_qs
from Crypto.Util.Padding import pad
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes

r, g, y, b, w, c = "\033[1;31m", "\033[1;32m", "\033[1;33m", "\033[1;34m", "\033[0m", "\033[1;36m"

TARGET_URL = "https://portal-as.ruijienetworks.com/api/auth/wifidog?stage=portal&gw_id=4c49684b2d2e&gw_sn=H1U82VB006839&gw_address=192.168.110.1&gw_port=2060&ip=192.168.110.180&mac=ea:4b:cc:49:db:bd&slot_num=16&nasip=192.168.1.63&ssid=VLAN233&ustate=0&mac_req=1&url=http%3A%2F%2F192.168.0.1%2F&chap_id=%5C311&chap_challenge=%5C251%5C002%5C152%5C160%5C153%5C313%5C221%5C035%5C277%5C321%5C256%5C070%5C153%5C351%5C231%5C142"

TELEGRAM_BOT_TOKEN = "" 
TELEGRAM_CHAT_ID = ""

LOG_FILE = "kuranomibypass_history.txt"
LICENSE_FILE = ".license_30days"

# ---------- 30 DAYS LICENSE SYSTEM ----------
def get_license_status():
    """Check if license is valid (30 days from first run)"""
    if os.path.exists(LICENSE_FILE):
        try:
            with open(LICENSE_FILE, "r") as f:
                first_run = datetime.fromisoformat(f.read().strip())
                expiry = first_run + timedelta(days=30)
                now = datetime.now()
                
                if now < expiry:
                    remaining = expiry - now
                    return True, expiry, remaining
                else:
                    return False, expiry, None
        except:
            pass
    
    # First time - create license
    try:
        with open(LICENSE_FILE, "w") as f:
            f.write(datetime.now().isoformat())
        expiry = datetime.now() + timedelta(days=30)
        return True, expiry, timedelta(days=30)
    except:
        return False, None, None

def format_remaining(remaining):
    if remaining is None:
        return "EXPIRED"
    days = remaining.days
    hours = remaining.seconds // 3600
    minutes = (remaining.seconds % 3600) // 60

    if days > 0:
        return f"{days}d {hours}h {minutes}m"
    elif hours > 0:
        return f"{hours}h {minutes}m"
    else:
        return f"{minutes}m"

def get_device_id():
    """Return static device ID"""
    return "30DAYS-LICENSE"

# ---------- MAIN CODE ----------
def clear():
    os.system('cls' if os.name == 'nt' else 'clear')

def Line():
    print(f"{y}-\033[1;00m"*os.get_terminal_size()[0])

def Logo():
    clear()
    dev_id = get_device_id()
    
    is_valid, expiry, remaining = get_license_status()
    
    if is_valid and remaining is not None:
        exp_str = format_remaining(remaining)
        status_text = f"{g}● ACTIVE{w}"
        exp_text = f"{g}{exp_str}{w}"
    elif is_valid and remaining is None:
        exp_str = "30 days remaining"
        status_text = f"{g}● ACTIVE (NEW){w}"
        exp_text = f"{g}30d 0h 0m{w}"
    else:
        status_text = f"{r}● EXPIRED{w}"
        exp_text = f"{r}License Expired!{w}"

    logo = rf"""{r}
          ____        _______    ________    ______    __       _ 
         / __ \      |__   __|  |__   _  |  | _____|  |   \    | |
        / /__\ \        |  |       | | | |  | |____   | |\ \   | |
       / ______ \       |  |       | | | |  |  ____|  | | \ \  | |
      / /      \ \      |  |       | | | |  | _____|  | |  \ \ | |
     / /        \ \   __|  |__   __| |_| |  | |____   | |   \ \| |
    /_/          \_\ |________| |________|  |______|  |_|    \___|

        {w}>> {g}Aiden Team 30-DAYS EDITION  {w}<<
  {y}--------------------------------------------------
   {w}License: {g}{dev_id}
   {w}Status: {status_text} {w}| Left: {exp_text}
   {w}Telegram: {g}@aiden2410 devloper: {w}Aiden Team
  {y}--------------------------------------------------{w}"""
    print(logo)
    
    # Show warning if expired
    if not is_valid:
        print(f"\n{r}┌───────────────────────────────────────┐")
        print(f"│  ⚠ LICENSE EXPIRED!                   │")
        print(f"│  Your 30-day trial has ended.         │")
        print(f"│  Contact @aiden2410 for renewal      │")
        print(f"└───────────────────────────────────────┘{w}")
        return False
    return True

def write_log(message):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_entry = f"[{timestamp}] {message}\n"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(log_entry)

async def send_telegram_alert(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": f"🚀 [Ruijie Pro Alert]\n{message}"}
    try:
        async with aiohttp.ClientSession() as session:
            await session.post(url, json=payload, timeout=5)
    except:
        pass

def parse_target_url(url_string):
    try:
        parsed_url = urlparse(url_string)
        params = parse_qs(parsed_url.query)
        gw_address = params.get('gw_address', ['192.168.110.1'])[0]
        chap_id = params.get('chap_id', [None])[0]
        chap_challenge = params.get('chap_challenge', [None])[0]
        return gw_address, chap_id, chap_challenge
    except:
        return "192.168.110.1", None, None

class WifiSetup:
    def __init__(self, gw_address, chap_id, chap_challenge):
        self.baseurl = f"http://{gw_address}:2060"
        self.username_get_url = self.baseurl + "/username_get"
        self.online_info_url = self.baseurl + "/user/online_info"
        self.logout_url = self.baseurl + "/user/logout"
        self.enc_key = "RjYkhwzx$2018!" 
        self.chap_id = chap_id
        self.chap_challenge = chap_challenge

    def start_setup(self):
        if not Logo():
            input(f"\n{r}License expired! Press Enter to exit...{w}")
            sys.exit(0)
        print(f"\n{c}[*] Starting Ruijie Wi-Fi Setup...{w}")
        status = self.unbind()
        Line()
        if not status:
            print(f"{y}[!] Warning: Unbind old session failed!{w}")
            write_log("Wi-Fi Setup executed - Unbind old session failed.")
        else:
            print(f"{g}[+] Old session unbinded successfully!{w}")
            write_log("Wi-Fi Setup executed - Old session unbinded successfully.")
            time.sleep(2)
        Line()

    def unbind(self):
        username = self.username_get()
        if not username: return False
        online_info = self.get_online_info(username)
        if not online_info: return False
        data = self.arrange_data(online_info)
        return self.logout(data, username)

    def username_get(self):
        try: return requests.get(self.username_get_url, timeout=5).json().get("username", None)
        except: return None

    def get_online_info(self, username):
        params = {"username": username, "usertype": "wifidog"}
        try: return requests.get(self.online_info_url, params=params, timeout=5).json()["data"]["list"][0]
        except: return None

    def arrange_data(self, info):
        repmac = info["mac"].replace(":", "")
        repmac = [repmac[i:i+4] for i in range(0, len(repmac), 4)]
        return {"ip": info["ip"], "mac": info["mac"], "ip_req": info["ip"], "mac_req": ".".join(repmac)}

    def encrypt_cryptojs(self, auth, enc_key):
        salt = get_random_bytes(8)
        key_iv = b''
        prev = b''
        while len(key_iv) < 48:
            prev = hashlib.md5(prev + enc_key.encode("utf-8") + salt).digest()
            key_iv += prev
        cipher = AES.new(key_iv[:32], AES.MODE_CBC, key_iv[32:48])
        return base64.b64encode(b"Salted__" + salt + cipher.encrypt(pad(auth.encode("utf-8"), AES.block_size))).decode("utf-8")

    def get_auth(self, username):
        if not self.chap_id or not self.chap_challenge: return None
        auth = unquote(self.chap_id) + unquote(self.chap_challenge) + username
        return self.encrypt_cryptojs(auth, self.enc_key)

    def logout(self, data, username):
        auth = self.get_auth(username)
        if not auth: return False
        payload = f"ip={data['ip']}&mac={data['mac']}&ip_req={data['ip_req']}&mac_req={data['mac_req']}&auth={auth}"
        try: return bool(requests.post(self.logout_url, data=payload, timeout=5).json().get("success"))
        except: return False

async def get_session_id(session, session_url, previous_session_id):
    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'accept-language': 'en-US,en;q=0.9',
        'referer': session_url,
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, logo/537.36)'
    }
    try:
        async with session.get(session_url, headers=headers, allow_redirects=True) as req:
            response = str(req.url)
            session_id = re.search(r"[?&]sessionId=([a-zA-Z0-9]+)", response)
            if session_id: 
                return session_id.group(1)
            return previous_session_id
    except:
        return previous_session_id

async def get_session_id_alt(session, session_url):
    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'accept-language': 'en-US,en;q=0.5',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/115.0',
        'connection': 'keep-alive',
        'upgrade-insecure-requests': '1',
    }
    try:
        async with session.get(session_url, headers=headers, allow_redirects=True, timeout=10) as req:
            response = str(req.url)
            patterns = [
                r"[?&]sessionId=([a-zA-Z0-9]+)",
                r"sessionId=([a-zA-Z0-9]+)",
                r"sid=([a-zA-Z0-9]+)"
            ]
            for pattern in patterns:
                session_id = re.search(pattern, response)
                if session_id:
                    return session_id.group(1)
            return False
    except:
        return False

class InternetAccess:
    def __init__(self, gw_address):
        if not Logo():
            input(f"\n{r}License expired! Press Enter to exit...{w}")
            sys.exit(0)
        self.ip = gw_address
        self.session_url = TARGET_URL
        print(f"\n[+] Active Pro Gateway IP: {self.ip}")

    async def main(self):
        await execute(self.session_url, self.ip)

async def get_smart_ping():
    targets = ["google.com", "8.8.8.8", "cloudflare.com"]
    for target in targets:
        ping = await asyncio.to_thread(ping3.ping, target, timeout=2)
        if ping is not None:
            ping_ms = int(ping * 1000)
            if ping_ms >= 100: return f"{r}{ping_ms} ms ({target}){w}"
            elif ping_ms >= 70: return f"{y}{ping_ms} ms ({target}){w}"
            return f"{g}{ping_ms} ms ({target}){w}"
    return f"{r}Offline{w}"

async def send(session, ip, session_id):
    headers = {
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'Accept-Language': 'en-US,en;q=0.9',
        'Connection': 'keep-alive',
        'User-Agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Mobile Safari/537.36',
    }
    params = {'token': session_id, 'phoneNumber': 'HELLO WORLD'}
    try:
        async with session.get(f'http://{ip}:2060/wifidog/auth?', params=params, headers=headers, allow_redirects=True) as req:
            response = str(req.url)
            if "http://www.baidu.com" in response or "portal-as.ruijienetworks.com" in response or "success.html" in response:
                return True
            return False
    except:
        return False

async def execute(session_url, ip):
    timeout = aiohttp.ClientTimeout(total=15)
    connector = aiohttp.TCPConnector(limit=512, ttl_dns_cache=300) 

    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        write_log("Internet Bypass service initialized.")
        await send_telegram_alert("Bypass Service Started Successfully! 🚀")

        HEARTBEAT_INTERVAL = 8
        SESSION_REFRESH_AFTER = 18
        refresh_counter = 0
        no_session_counter = 0
        consecutive_failures = 0

        try:
            previous_session_id = None
            session_id = None

            while session_id is None:
                print(f"{g}[*] Extracting stable session id...{w}")
                Line()
                session_id = await get_session_id(session, session_url, previous_session_id)
                if session_id:
                    previous_session_id = session_id
                    print(f"{g}[+] Valid Session ID Locked: {session_id}{w}")
                    Line()
                    no_session_counter = 0
                else:
                    no_session_counter += 1
                    wait_time = min(5 + no_session_counter, 15)
                    print(f"{y}[!] Target Server Busy. Sleeping for {wait_time}s... (Attempt {no_session_counter}){w}")
                    Line()
                    await asyncio.sleep(wait_time)

                    if no_session_counter >= 10:
                        print(f"{c}[*] Trying alternative session extraction method...{w}")
                        session_id = await get_session_id_alt(session, session_url)
                        if session_id:
                            print(f"{g}[+] Alternative method worked! Session: {session_id}{w}")
                            break
                        no_session_counter = 0

            while True:
                try:
                    send_status = await send(session, ip, session_id)
                    ping = await get_smart_ping()

                    if not send_status:
                        consecutive_failures += 1
                        print(f"{r}[!] Connection issue #{consecutive_failures}. Recovering...{w}")
                        write_log(f"Connection issue #{consecutive_failures}. Ping: {ping}")

                        new_session_id = await get_session_id(session, session_url, session_id)
                        if new_session_id:
                            session_id = new_session_id
                            consecutive_failures = 0
                            print(f"{g}[+] Session recovered! New ID: {session_id}{w}")
                            await send_telegram_alert(f"✓ Connection recovered! Session renewed.")
                        else:
                            await asyncio.sleep(2)
                            new_session_id = await get_session_id(session, session_url, session_id)
                            if new_session_id:
                                session_id = new_session_id
                                consecutive_failures = 0
                                print(f"{g}[+] Session recovered after delay!{w}")
                            elif consecutive_failures >= 8:
                                print(f"{r}[!] Critical: Cannot recover connection. Restarting session acquisition...{w}")
                                session_id = None
                                while session_id is None:
                                    session_id = await get_session_id(session, session_url, None)
                                    if not session_id:
                                        await asyncio.sleep(3)
                                consecutive_failures = 0
                                print(f"{g}[+] Session re-acquired!{w}")
                        Line()
                    else:
                        if consecutive_failures > 0:
                            print(f"{g}[+] Connection stabilized after {consecutive_failures} failures!{w}")
                            consecutive_failures = 0

                        ping_ms_match = re.search(r'(\d+)', ping)
                        ping_ms = int(ping_ms_match.group(1)) if ping_ms_match and "ms" in ping else 999
                        if ping_ms < 100:
                            status_icon = f"{g}●{w}"
                        elif ping_ms < 200:
                            status_icon = f"{y}●{w}"
                        else:
                            status_icon = f"{r}●{w}"

                        print(f"{g}[+] {status_icon} Connection Active [Latency: {ping_ms}ms]{w}")
                        Line()

                    print(f"{b}[*] Network Latency: {ping}{w}")
                    print(f"{c}[*] Session: {session_id[:8] if session_id else 'None'}... | Next heartbeat: {HEARTBEAT_INTERVAL}s | Refresh in: {SESSION_REFRESH_AFTER - refresh_counter}{w}")
                    Line()

                    await asyncio.sleep(HEARTBEAT_INTERVAL)
                    refresh_counter += 1

                    if refresh_counter >= SESSION_REFRESH_AFTER:
                        print(f"{c}[*] Scheduled session refresh...{w}")
                        write_log("Session Layer refreshed automatically.")

                        new_session_id = await get_session_id(session, session_url, session_id)
                        if new_session_id:
                            session_id = new_session_id
                            print(f"{g}[+] Session refreshed! New ID: {session_id[:12]}...{w}")
                            await send_telegram_alert(f"🔄 Session Refreshed. Ping: {ping}")
                        else:
                            print(f"{y}[!] Refresh failed, trying alt method...{w}")
                            new_session_id = await get_session_id_alt(session, session_url)
                            if new_session_id:
                                session_id = new_session_id
                                print(f"{g}[+] Alt refresh worked!{w}")
                            else:
                                print(f"{r}[!] Refresh failed, keeping old session{w}")

                        refresh_counter = 0
                        Line()

                except asyncio.TimeoutError:
                    print(f"{y}[!] Timeout, retrying...{w}")
                    await asyncio.sleep(1)
                except Exception as e:
                    print(f"{r}[!] Error: {e}{w}")
                    write_log(f"Loop error: {e}")
                    await asyncio.sleep(2)

        except KeyboardInterrupt:
            write_log("Process stopped by User.")
            sys.exit(0)
        except Exception as e:
            write_log(f"Process crashed with error: {e}")
            sys.exit(0)

def show_menu():
    print(f"""{c}
  ┌───────────────────────────────────────┐
  │      KURANOMI 30-DAYS EDITION        │
  ├───────────────────────────────────────┤
  │  {w}[1] {g}⚙️  Wi-Fi Setup                   {c}│
  │  {w}[2] {g}🚀  Internet Bypass (Direct)       {c}│
  │  {w}[3] {r}❌  Logout                         {c}│
  └───────────────────────────────────────┘{w}""")

async def main():
    gw_address, chap_id, chap_challenge = parse_target_url(TARGET_URL)

    while True:
        if not Logo():
            input(f"\n{r}License expired! Press Enter to exit...{w}")
            sys.exit(0)
            
        show_menu()
        choice = input(f"  {y}Choose Menu >>> {w}").strip()

        if choice == '1':
            setup = WifiSetup(gw_address, chap_id, chap_challenge)
            setup.start_setup()
            input(f"\n{y}Press Enter to return to menu...{w}")
        elif choice == '2':
            access = InternetAccess(gw_address)
            await access.main()
            break
        elif choice == '3':
            write_log("User logged out manually.")
            sys.exit(0)

if __name__ == "__main__":
    try: 
        asyncio.run(main())
    except KeyboardInterrupt: 
        sys.exit(0)