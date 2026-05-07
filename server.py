import socket
import json
import os
import threading
from datetime import datetime

# Configuration
SERVER_HOST = 'localhost'
SERVER_PORT = 5000
FILES_DIR = 'files'
HISTORY_FILE = 'file_history.json'
DEFAULT_USER = 'student'
DEFAULT_PASSWORD = '1234'


def ensure_files_dir():
    """Ensure files directory exists"""
    if not os.path.exists(FILES_DIR):
        os.makedirs(FILES_DIR)
        print(f"✓ Directory '{FILES_DIR}' created")


def authenticate(username, password):
    """Authenticate user"""
    return username == DEFAULT_USER and password == DEFAULT_PASSWORD


# ==================== HISTORY HELPERS ====================

history_lock = threading.Lock()

def load_history():
    """Load operation history from JSON file"""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_history(history):
    """Save operation history to JSON file"""
    with open(HISTORY_FILE, 'w') as f:
        json.dump(history, f, indent=2)


def log_operation(filename, operation, user):
    """Log a file operation to the history file"""
    with history_lock:
        history = load_history()
        if filename not in history:
            history[filename] = []
        history[filename].append({
            'operation': operation,
            'user': user,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
        save_history(history)


def rename_history_key(old_name, new_name):
    """Rename the history key when a file is renamed"""
    with history_lock:
        history = load_history()
        if old_name in history:
            history[new_name] = history.pop(old_name)
            # Log the rename under the new key
            history[new_name].append({
                'operation': f'renamed from {old_name}',
                'user': 'system',
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
        save_history(history)


# ==================== CLIENT HANDLER ====================

def handle_client(conn, addr):
    """Handle client connection"""
    print(f"\n🔗 Client connected from {addr}")
    authenticated = False
    current_user = None

    try:
        while True:
            # Receive request
            request_data = conn.recv(4096).decode('utf-8')
            if not request_data:
                break

            try:
                request = json.loads(request_data)
                command = request.get('command')

                print(f"📨 Command received: {command}")

                # ── Authentication ──────────────────────────────────────────
                if command == 'login':
                    username = request.get('username')
                    password = request.get('password')

                    if authenticate(username, password):
                        authenticated = True
                        current_user = username
                        response = {'status': 'success', 'message': f'Welcome {username}!'}
                        print(f"✓ User {username} authenticated")
                    else:
                        response = {'status': 'error', 'message': 'Invalid credentials'}
                        print(f"✗ Authentication failed for user {username}")

                elif not authenticated:
                    response = {'status': 'error', 'message': 'Not authenticated. Use login first'}

                # ── create_file ──────────────────────────────────────────────
                elif command == 'create_file':
                    filename = request.get('filename')
                    content = request.get('content', '')

                    filepath = os.path.join(FILES_DIR, filename)
                    with open(filepath, 'w') as f:
                        f.write(content)

                    log_operation(filename, 'created', current_user)
                    response = {'status': 'success', 'message': f'File {filename} created on server'}
                    print(f"✓ File created: {filename}")

                # ── upload ───────────────────────────────────────────────────
                elif command == 'upload':
                    filename = request.get('filename')
                    content = request.get('content')

                    filepath = os.path.join(FILES_DIR, filename)
                    with open(filepath, 'w') as f:
                        f.write(content)

                    log_operation(filename, 'uploaded', current_user)
                    response = {'status': 'success', 'message': f'File {filename} uploaded'}
                    print(f"✓ File uploaded: {filename}")

                # ── rename_file ──────────────────────────────────────────────
                elif command == 'rename_file':
                    old_name = request.get('old_name')
                    new_name = request.get('new_name')

                    if not old_name or not new_name:
                        response = {'status': 'error', 'message': 'Missing old_name or new_name'}
                    else:
                        old_path = os.path.join(FILES_DIR, old_name)
                        new_path = os.path.join(FILES_DIR, new_name)

                        if not os.path.exists(old_path):
                            response = {'status': 'error', 'message': f'File "{old_name}" not found on server'}
                        elif os.path.exists(new_path):
                            response = {'status': 'error', 'message': f'File "{new_name}" already exists on server'}
                        else:
                            os.rename(old_path, new_path)
                            rename_history_key(old_name, new_name)
                            log_operation(new_name, f'renamed from {old_name}', current_user)
                            response = {'status': 'success', 'message': f'File renamed: "{old_name}" → "{new_name}"'}
                            print(f"✓ File renamed: {old_name} → {new_name}")

                # ── read_file ────────────────────────────────────────────────
                elif command == 'read_file':
                    filename = request.get('filename')

                    if not filename:
                        response = {'status': 'error', 'message': 'Missing filename'}
                    else:
                        filepath = os.path.join(FILES_DIR, filename)
                        if not os.path.exists(filepath):
                            response = {'status': 'error', 'message': f'File "{filename}" not found on server'}
                        else:
                            with open(filepath, 'r') as f:
                                content = f.read()
                            log_operation(filename, 'read', current_user)
                            response = {'status': 'success', 'filename': filename, 'content': content}
                            print(f"✓ File read: {filename}")

                # ── download ─────────────────────────────────────────────────
                elif command == 'download':
                    filename = request.get('filename')

                    if not filename:
                        response = {'status': 'error', 'message': 'Missing filename'}
                    else:
                        filepath = os.path.join(FILES_DIR, filename)
                        if not os.path.exists(filepath):
                            response = {'status': 'error', 'message': f'File "{filename}" not found on server'}
                        else:
                            with open(filepath, 'r') as f:
                                content = f.read()
                            log_operation(filename, 'downloaded', current_user)
                            response = {'status': 'success', 'filename': filename, 'content': content,
                                        'message': f'File "{filename}" ready for download'}
                            print(f"✓ File downloaded: {filename}")

                # ── edit_file ────────────────────────────────────────────────
                elif command == 'edit_file':
                    filename = request.get('filename')
                    new_content = request.get('content')

                    if not filename or new_content is None:
                        response = {'status': 'error', 'message': 'Missing filename or content'}
                    else:
                        filepath = os.path.join(FILES_DIR, filename)
                        if not os.path.exists(filepath):
                            response = {'status': 'error', 'message': f'File "{filename}" not found on server'}
                        else:
                            with open(filepath, 'w') as f:
                                f.write(new_content)
                            log_operation(filename, 'edited', current_user)
                            response = {'status': 'success', 'message': f'File "{filename}" updated successfully'}
                            print(f"✓ File edited: {filename}")

                # ── see_file_operation_history ───────────────────────────────
                elif command == 'see_file_operation_history':
                    filename = request.get('filename')

                    if not filename:
                        response = {'status': 'error', 'message': 'Missing filename'}
                    else:
                        with history_lock:
                            history = load_history()
                        file_history = history.get(filename, [])

                        if not file_history:
                            response = {
                                'status': 'success',
                                'filename': filename,
                                'history': [],
                                'message': f'No history found for "{filename}"'
                            }
                        else:
                            response = {
                                'status': 'success',
                                'filename': filename,
                                'history': file_history,
                                'message': f'History for "{filename}" ({len(file_history)} entries)'
                            }
                        print(f"✓ History requested for: {filename}")

                # ── list_files ───────────────────────────────────────────────
                elif command == 'list_files':
                    files = os.listdir(FILES_DIR)
                    response = {'status': 'success', 'files': files}
                    print(f"✓ Files listed: {len(files)} files found")

                # ── logout ───────────────────────────────────────────────────
                elif command == 'logout':
                    authenticated = False
                    current_user = None
                    response = {'status': 'success', 'message': 'Logged out'}
                    print(f"✓ User logged out")

                else:
                    response = {'status': 'error', 'message': f'Unknown command: {command}'}

            except Exception as e:
                response = {'status': 'error', 'message': str(e)}
                print(f"✗ Error: {str(e)}")

            # Send response
            conn.send(json.dumps(response).encode('utf-8'))

    except Exception as e:
        print(f"✗ Connection error: {str(e)}")
    finally:
        conn.close()
        print(f"🔌 Client disconnected from {addr}")


def start_server():
    """Start FTP server"""
    ensure_files_dir()

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((SERVER_HOST, SERVER_PORT))
    server_socket.listen(5)

    print("=" * 60)
    print("🚀 FTP SERVER STARTED")
    print("=" * 60)
    print(f"Host: {SERVER_HOST}")
    print(f"Port: {SERVER_PORT}")
    print(f"Files Directory: {FILES_DIR}")
    print(f"Default User: {DEFAULT_USER}")
    print(f"Default Password: {DEFAULT_PASSWORD}")
    print("=" * 60)

    try:
        while True:
            conn, addr = server_socket.accept()
            client_thread = threading.Thread(target=handle_client, args=(conn, addr))
            client_thread.daemon = True
            client_thread.start()
    except KeyboardInterrupt:
        print("\n\n⛔ Server shutting down...")
    finally:
        server_socket.close()


if __name__ == '__main__':
    start_server()