import socket
import json
import os
from pathlib import Path

# Configuration
SERVER_HOST = 'localhost'
SERVER_PORT = 5000
LOCAL_FILES_DIR = 'local_files'

class FTPClient:
    def __init__(self):
        self.socket = None
        self.authenticated = False
        self.current_user = None
        self.ensure_local_dir()

    def ensure_local_dir(self):
        """Ensure local files directory exists"""
        if not os.path.exists(LOCAL_FILES_DIR):
            os.makedirs(LOCAL_FILES_DIR)
            print(f"✓ Local directory '{LOCAL_FILES_DIR}' created")

    def connect(self):
        """Connect to FTP server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((SERVER_HOST, SERVER_PORT))
            print(f"✓ Connected to {SERVER_HOST}:{SERVER_PORT}")
        except Exception as e:
            print(f"✗ Connection failed: {str(e)}")
            return False
        return True

    def send_command(self, command_data):
        """Send command to server and receive response"""
        try:
            self.socket.send(json.dumps(command_data).encode('utf-8'))
            response = self.socket.recv(4096).decode('utf-8')
            return json.loads(response)
        except Exception as e:
            print(f"✗ Error: {str(e)}")
            return {'status': 'error', 'message': str(e)}

    # ==================== HELPER ====================

    def _pick_server_file(self, prompt="Select a file"):
        """
        Helper: fetch file list from server and let the user pick one.
        Returns the chosen filename string, or None if cancelled / error.
        """
        command = {'command': 'list_files'}
        response = self.send_command(command)

        if response['status'] != 'success':
            print(f"✗ Could not retrieve file list: {response['message']}")
            return None

        files = response.get('files', [])
        if not files:
            print("✗ No files on server")
            return None

        print(f"\n📂 Files on server:")
        for i, f in enumerate(files, 1):
            print(f"  {i}. {f}")

        choice = input(f"{prompt} (number or name): ").strip()

        try:
            index = int(choice) - 1
            if 0 <= index < len(files):
                return files[index]
            else:
                print("✗ Invalid number")
                return None
        except ValueError:
            if choice in files:
                return choice
            print(f"✗ File '{choice}' not found on server")
            return None

    # ==================== IMPLEMENTED COMMANDS ====================

    def login(self, username, password):
        """Login to server"""
        command = {
            'command': 'login',
            'username': username,
            'password': password
        }
        response = self.send_command(command)

        if response['status'] == 'success':
            self.authenticated = True
            self.current_user = username
            print(f"✓ {response['message']}")
        else:
            print(f"✗ {response['message']}")

        return response['status'] == 'success'

    def create_file(self):
        """Create a file locally"""
        print("\n📝 CREATE FILE (Local)")
        print("-" * 40)

        filename = input("Enter filename (with extension): ").strip()
        if not filename:
            print("✗ Invalid filename")
            return

        extension = input("Enter extension (or press Enter to skip): ").strip()
        if extension and not extension.startswith('.'):
            extension = '.' + extension

        if extension:
            filename = filename if filename.endswith(extension) else filename + extension

        content = input("Enter file content: ").strip()

        filepath = os.path.join(LOCAL_FILES_DIR, filename)
        try:
            with open(filepath, 'w') as f:
                f.write(content)
            print(f"✓ Local file '{filename}' created in {LOCAL_FILES_DIR}/")
        except Exception as e:
            print(f"✗ Error creating file: {str(e)}")

    def upload(self):
        """Upload file from local to server"""
        print("\n📤 UPLOAD FILE")
        print("-" * 40)

        try:
            files = os.listdir(LOCAL_FILES_DIR)
            if not files:
                print("✗ No files in local directory")
                return

            print("Available files:")
            for i, file in enumerate(files, 1):
                print(f"  {i}. {file}")

            choice = input("Enter file number or name: ").strip()

            try:
                file_index = int(choice) - 1
                if 0 <= file_index < len(files):
                    filename = files[file_index]
                else:
                    print("✗ Invalid choice")
                    return
            except ValueError:
                filename = choice

            filepath = os.path.join(LOCAL_FILES_DIR, filename)
            if not os.path.exists(filepath):
                print(f"✗ File '{filename}' not found")
                return

            with open(filepath, 'r') as f:
                content = f.read()

            command = {
                'command': 'upload',
                'filename': filename,
                'content': content
            }
            response = self.send_command(command)

            if response['status'] == 'success':
                print(f"✓ {response['message']}")
            else:
                print(f"✗ {response['message']}")

        except Exception as e:
            print(f"✗ Error: {str(e)}")

    # ==================== STUDENT TASKS (IMPLEMENTED) ====================

    def rename_file(self):
        """Rename a file on server"""
        print("\n✏️  RENAME FILE (Server)")
        print("-" * 40)

        old_name = self._pick_server_file("Select file to rename")
        if not old_name:
            return

        new_name = input("Enter new filename: ").strip()
        if not new_name:
            print("✗ Invalid new filename")
            return

        command = {
            'command': 'rename_file',
            'old_name': old_name,
            'new_name': new_name
        }
        response = self.send_command(command)

        if response['status'] == 'success':
            print(f"✓ {response['message']}")
        else:
            print(f"✗ {response['message']}")

    def read_file(self):
        """Read file content from server"""
        print("\n📖 READ FILE (Server)")
        print("-" * 40)

        filename = self._pick_server_file("Select file to read")
        if not filename:
            return

        command = {
            'command': 'read_file',
            'filename': filename
        }
        response = self.send_command(command)

        if response['status'] == 'success':
            print(f"\n── Content of '{filename}' " + "─" * 30)
            print(response.get('content', '(empty file)'))
            print("─" * 50)
        else:
            print(f"✗ {response['message']}")

    def download(self):
        """Download file from server to local"""
        print("\n📥 DOWNLOAD FILE")
        print("-" * 40)

        filename = self._pick_server_file("Select file to download")
        if not filename:
            return

        command = {
            'command': 'download',
            'filename': filename
        }
        response = self.send_command(command)

        if response['status'] == 'success':
            content = response.get('content', '')
            local_path = os.path.join(LOCAL_FILES_DIR, filename)

            try:
                with open(local_path, 'w') as f:
                    f.write(content)
                print(f"✓ File '{filename}' saved to {LOCAL_FILES_DIR}/")
            except Exception as e:
                print(f"✗ Could not save file locally: {str(e)}")
        else:
            print(f"✗ {response['message']}")

    def edit_file(self):
        """Edit file on server"""
        print("\n🛠️  EDIT FILE (Server)")
        print("-" * 40)

        filename = self._pick_server_file("Select file to edit")
        if not filename:
            return

        # Show current content first
        read_cmd = {'command': 'read_file', 'filename': filename}
        read_resp = self.send_command(read_cmd)
        if read_resp['status'] == 'success':
            print(f"\nCurrent content of '{filename}':")
            print("─" * 40)
            print(read_resp.get('content', '(empty)'))
            print("─" * 40)

        print("\nEnter new content (press Enter twice to finish):")
        lines = []
        while True:
            line = input()
            if line == "" and lines and lines[-1] == "":
                break
            lines.append(line)

        new_content = "\n".join(lines).rstrip()

        command = {
            'command': 'edit_file',
            'filename': filename,
            'content': new_content
        }
        response = self.send_command(command)

        if response['status'] == 'success':
            print(f"✓ {response['message']}")
        else:
            print(f"✗ {response['message']}")

    def see_file_operation_history(self):
        """See file operation history on server"""
        print("\n📜 SEE FILE OPERATION HISTORY")
        print("-" * 40)

        filename = self._pick_server_file("Select file to view history")
        if not filename:
            return

        command = {
            'command': 'see_file_operation_history',
            'filename': filename
        }
        response = self.send_command(command)

        if response['status'] == 'success':
            history = response.get('history', [])
            print(f"\n── History for '{filename}' ──────────────────────")
            if not history:
                print("  (no history recorded)")
            else:
                for i, entry in enumerate(history, 1):
                    print(f"  {i:>2}. [{entry['timestamp']}]  {entry['operation']:15s}  by {entry['user']}")
            print("─" * 50)
        else:
            print(f"✗ {response['message']}")

    # ==================== OTHER COMMANDS ====================

    def list_files(self):
        """List files on server"""
        command = {'command': 'list_files'}
        response = self.send_command(command)

        if response['status'] == 'success':
            files = response.get('files', [])
            if files:
                print(f"\n📂 Files on server ({len(files)} total):")
                for file in files:
                    print(f"  • {file}")
            else:
                print("\n✗ No files on server")
        else:
            print(f"✗ {response['message']}")

    def logout(self):
        """Logout from server"""
        command = {'command': 'logout'}
        response = self.send_command(command)

        if response['status'] == 'success':
            self.authenticated = False
            self.current_user = None
            print(f"✓ {response['message']}")
        else:
            print(f"✗ {response['message']}")

    def disconnect(self):
        """Disconnect from server"""
        if self.socket:
            self.socket.close()
            print("✓ Disconnected from server")

    def show_menu(self):
        """Show main menu"""
        print("\n" + "=" * 60)
        print("🌐 FTP CLIENT")
        print("=" * 60)
        if self.authenticated:
            print(f"User: {self.current_user} ✓")
        else:
            print("Status: Not authenticated")
        print("=" * 60)
        print("\n1. Login")
        print("2. Create File (Local)")
        print("3. Upload File")
        print("4. Rename File (Server)")
        print("5. Read File (Server)")
        print("6. Download File")
        print("7. Edit File (Server)")
        print("8. See File Operation History")
        print("9. List Files on Server")
        print("10. Logout")
        print("h. Help (afiseaza meniu)")
        print("0. Exit")
        print("-" * 60)

    def show_status(self):
        """Show user status without full menu"""
        if self.authenticated:
            print(f"\n✓ Logged in as: {self.current_user}")
        else:
            print("\n✗ Not authenticated")

    def run(self):
        """Main client loop"""
        if not self.connect():
            return

        self.show_menu()

        while True:
            self.show_status()
            choice = input("Enter choice (or 'h' for help): ").strip().lower()

            if choice == '1':
                if not self.authenticated:
                    username = input("Username: ").strip()
                    password = input("Password: ").strip()
                    self.login(username, password)
                else:
                    print("✓ Already authenticated")

            elif choice == '2':
                self.create_file()

            elif choice == '3':
                if self.authenticated:
                    self.upload()
                else:
                    print("✗ Please login first")

            elif choice == '4':
                if self.authenticated:
                    self.rename_file()
                else:
                    print("✗ Please login first")

            elif choice == '5':
                if self.authenticated:
                    self.read_file()
                else:
                    print("✗ Please login first")

            elif choice == '6':
                if self.authenticated:
                    self.download()
                else:
                    print("✗ Please login first")

            elif choice == '7':
                if self.authenticated:
                    self.edit_file()
                else:
                    print("✗ Please login first")

            elif choice == '8':
                if self.authenticated:
                    self.see_file_operation_history()
                else:
                    print("✗ Please login first")

            elif choice == '9':
                if self.authenticated:
                    self.list_files()
                else:
                    print("✗ Please login first")

            elif choice == '10':
                if self.authenticated:
                    self.logout()
                else:
                    print("✗ Not authenticated")

            elif choice == 'h':
                self.show_menu()

            elif choice == '0':
                print("\n👋 Goodbye!")
                self.disconnect()
                break

            else:
                print("✗ Invalid choice. Type 'h' for help.")


if __name__ == '__main__':
    client = FTPClient()
    client.run()