import socket
import os

# Proxy server host and port
HOST, PORT = 'localhost', 9999

# 多個 backend server 設定
backend_servers = [
    ('localhost', 8001),
    ('localhost', 8002)
]

# Round Robin index
current_backend = 0  # 全域變數，用來記錄下次該選哪個 backend
CACHE_DIR = "cache"  # Cache directory name

COOKIE_NAME = "sticky_backend"  # Sticky session cookie name

def get_next_backend():
    """
    Round Robin 選擇下一個 backend server
    """
    global current_backend
    backend = backend_servers[current_backend]
    current_backend = (current_backend + 1) % len(backend_servers)
    return backend

def send_error_response(client_sock, status_code, message):
    """
    回傳標準 HTTP 錯誤頁面（僅支援 502, 504）
    """
    body = f"<html><body><h1>{status_code} {message}</h1></body></html>"
    response = (
        f"HTTP/1.1 {status_code} {message}\r\n"
        "Content-Type: text/html\r\n"
        f"Content-Length: {len(body)}\r\n"
        "\r\n"
        f"{body}"
    )
    try:
        client_sock.sendall(response.encode())
    except Exception:
        pass  # 避免 client 已中斷連線時出現額外錯誤

def parse_cookies(request):
    cookies = {}
    for line in request.split('\r\n'):
        if line.startswith("Cookie:"):
            cookie_str = line.split(":", 1)[1].strip()
            for pair in cookie_str.split(";"):
                if "=" in pair:
                    key, val = pair.strip().split("=", 1)
                    cookies[key] = val
    return cookies


# 建立並監聽 Proxy server
serverSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
serverSocket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
serverSocket.bind((HOST, PORT))
serverSocket.listen(1)

while True:
    print('Ready to serve...')
    client_socket, client_address = serverSocket.accept()
    print('Received a connection from:', client_address)

    try:
        set_cookie = False
        timeout_occurred = False
        cache_hit = False
        request = client_socket.recv(4096).decode()
        if not request:
            client_socket.close()
            continue

        request_line = request.splitlines()[0]
        filename = request_line.split()[1].lstrip('/')
        # 僅保留檔名部分，防止路徑穿越
        filename = os.path.basename(filename)
        print("Requested file:", filename)
        file_path = os.path.join(CACHE_DIR, filename)

        ## Cache check
        try:  
            with open(file_path, "rb") as cache_file:
                output_data = cache_file.read()

            response = b"HTTP/1.1 200 OK\r\n\r\n" + output_data
            client_socket.sendall(response)
            print(f"Cache Hit: {filename}, no backend server is required for this request.")
            cache_hit = True
        except FileNotFoundError:
            print(f"Cache Miss, relaying to backend.")
            # Sticky Session handling
            cookies = parse_cookies(request)
            sticky = cookies.get(COOKIE_NAME)
            web_server_host, web_server_port = None, None

            if sticky and any(f"{host}:{port}" == sticky for host, port in backend_servers):
                print(f"Sticky cookie found. Routing to {sticky}")
                web_server_host, web_server_port = sticky.split(":")
                web_server_port = int(web_server_port)
            else:
                web_server_host, web_server_port = get_next_backend()
                set_cookie = True
                print(f"No valid sticky cookie. Using Round Robin: {web_server_host}:{web_server_port}")     
            ###

            web_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            web_socket.settimeout(3)  # 設定 timeout，避免卡住

            try:
                print(f"Trying to connect to the web server {web_server_host}:{web_server_port}")
                web_socket.connect((web_server_host, web_server_port))
            except Exception:
                # 連線失敗（如 server 沒開），回 502
                print(f"[Error] Connect to backend {web_server_host}:{web_server_port} failed.")
                send_error_response(client_socket, 502, "Bad Gateway")
                web_socket.close()
                client_socket.close()
                continue

            web_socket.sendall(request.encode())
            print("Sent the request to the web server successfully")

            response = b""
            
            while True:
                try:
                    data = web_socket.recv(4096)
                    if not data:
                        break
                    response += data
                except socket.timeout:
                    print(f"[Timeout] Backend {web_server_host}:{web_server_port} response timeout.")
                    send_error_response(client_socket, 504, "Gateway Timeout")
                    timeout_occurred = True
                    break   

            if timeout_occurred == False: 

                # Add Set-Cookie header if selected by Round Robin
                if set_cookie:
                    parts = response.split(b"\r\n\r\n", 1)
                    if len(parts) == 2:
                        cookie_header = f"Set-Cookie: {COOKIE_NAME}={web_server_host}:{web_server_port}; Path=/"
                        headers = parts[0].decode() + "\r\n" + cookie_header
                        response = headers.encode() + b"\r\n\r\n" + parts[1]
                        print(f"The ‘Set-Cookie:‘ header is added to the response.")   

                # Handle 404 Not Found           
                if b"404 Not Found" in response:
                    client_socket.sendall(response)
                    print("404 Not Found, not cached")
                else:
                    print(f"Receive 200 OK from the backend:{web_server_host}:{web_server_port}.")
                    parts = response.split(b"\r\n\r\n", 1)
                    if len(parts) == 2 and timeout_occurred == False:
                        os.makedirs(os.path.dirname(file_path), exist_ok=True)
                        with open(file_path, 'wb') as cache_file:
                            cache_file.write(parts[1])
                        print("Response Cached:", filename)
                    client_socket.sendall(response)
                    print("The browser received the cookie.")

        except Exception as e:
            print("Illegal request ", e)
        finally:
            if not cache_hit:
                web_socket.close()
    finally:
        client_socket.close()
        print("Closed connection with client")
