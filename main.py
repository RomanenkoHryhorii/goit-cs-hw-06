import mimetypes
import pathlib
import socket
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, unquote_plus
from multiprocessing import Process
import json
from datetime import datetime
from pymongo import MongoClient

# Налаштування
HTTP_PORT = 3000
SOCKET_PORT = 5000
HTTP_HOST = '0.0.0.0'
SOCKET_HOST = '127.0.0.1' # Socket-сервер слухає локально всередині контейнера
MONGO_URI = 'mongodb://mongo:27017'

class HttpHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        data = self.rfile.read(int(self.headers['Content-Length']))
        # Декодуємо дані форми
        data_parse = unquote_plus(data.decode())
        # Перетворюємо рядок "key=value&key2=value2" у словник
        data_dict = {key: value for key, value in [el.split('=') for el in data_parse.split('&')]}
        
        # Відправляємо дані на Socket-сервер
        self.send_data_to_socket(data_dict)
        
        # Редірект назад на форму або головну
        self.send_response(302)
        self.send_header('Location', '/')
        self.end_headers()

    def do_GET(self):
        pr_url = urlparse(self.path)
        if pr_url.path == '/':
            self.send_html_file('front-init/index.html')
        elif pr_url.path == '/message.html':
            self.send_html_file('front-init/message.html')
        else:
            if pathlib.Path().joinpath('front-init', pr_url.path[1:]).exists():
                self.send_static()
            else:
                self.send_html_file('front-init/error.html', 404)

    def send_html_file(self, filename, status=200):
        self.send_response(status)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        with open(filename, 'rb') as fd:
            self.wfile.write(fd.read())

    def send_static(self):
        self.send_response(200)
        mt = mimetypes.guess_type(self.path)
        if mt:
            self.send_header("Content-type", mt[0])
        else:
            self.send_header("Content-type", 'text/plain')
        self.end_headers()
        # Шлях до статики
        with open(f'front-init/{self.path}', 'rb') as file:
            self.wfile.write(file.read())

    def send_data_to_socket(self, data):
        # Відкриваємо UDP з'єднання
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        server = (SOCKET_HOST, SOCKET_PORT)
        # Перетворюємо словник у JSON-рядок, а потім у байти
        message = json.dumps(data).encode()
        sock.sendto(message, server)
        sock.close()

def run_http_server():
    server_address = (HTTP_HOST, HTTP_PORT)
    http = HTTPServer(server_address, HttpHandler)
    logging.info(f"Starting http server on port {HTTP_PORT}")
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        http.server_close()

def run_socket_server():
    # UDP Socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((SOCKET_HOST, SOCKET_PORT))
    logging.info(f"Starting socket server on port {SOCKET_PORT}")
    
    # Підключення до MongoDB
    try:
        client = MongoClient(MONGO_URI)
        db = client['message_db']
        collection = db['messages']
        logging.info("Connected to MongoDB")
    except Exception as e:
        logging.error(f"Error connecting to MongoDB: {e}")
        return

    try:
        while True:
            data, addr = sock.recvfrom(1024)
            data_dict = json.loads(data.decode())
            
            # Додаємо час отримання
            data_dict['date'] = str(datetime.now())
            
            # Запис у БД
            collection.insert_one(data_dict)
            logging.info(f"Saved message from {data_dict.get('username')}")
            
    except KeyboardInterrupt:
        logging.info(f"Stopping socket server")
    finally:
        sock.close()

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format="%(threadName)s %(message)s")
    
    # Запускаємо сервери у різних процесах
    http_process = Process(target=run_http_server)
    socket_process = Process(target=run_socket_server)
    
    http_process.start()
    socket_process.start()
    
    http_process.join()
    socket_process.join()