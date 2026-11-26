import socket
import os
import time 
HOST, PORT = '127.0.0.1', 8001  # backend_server1 用 8001

serverSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
serverSocket.bind((HOST, PORT))
serverSocket.listen(1)

while True:
    print('Ready to serve...')
    connectionSocket, address = serverSocket.accept()
    print(str(address) + " connected")

    try:
        message = connectionSocket.recv(1024).decode()
        if message == "":
            message = "/ /"
        print(f"client's request message: \n {message}")
        filename = message.split()[1][1:]
        print(f"Extract the filename: {filename}")

        # 若沒指定檔名，預設 index.html
        if filename == "":
            filename = "index.html"

        with open(filename, encoding='utf-8') as f:
            outputdata = f.readlines()

        # time.sleep(10)

        connectionSocket.send('HTTP/1.1 200 OK\r\n\r\n'.encode())
        for line in outputdata:
            connectionSocket.sendall(line.encode())
        # 加註 backend 識別
        connectionSocket.sendall("<!-- Backend 1 -->".encode())
        connectionSocket.close()

    except IOError:
        connectionSocket.send("HTTP/1.1 404 Not Found\r\nContent-Type: text/html\r\n\r\n".encode())
        connectionSocket.send("<html><body><h1>404 Not Found (Backend 1)</h1></body></html>".encode())
        connectionSocket.close()
