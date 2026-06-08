import os
import sys
import shutil
import subprocess

root_dir = os.path.dirname(os.path.abspath(__file__))
python_app_dir = os.path.join(root_dir, "python_app")
whatsapp_service_dir = os.path.join(root_dir, "whatsapp_service")
build_temp_dir = os.path.join(root_dir, "build_temp_service")

# 1. Clean up old build files
print("Cleaning old build folders...")
for folder in ["dist", build_temp_dir]:
    dir_path = os.path.join(python_app_dir, folder) if folder != build_temp_dir else folder
    if os.path.exists(dir_path):
        print(f"Removing {dir_path}...")
        shutil.rmtree(dir_path, ignore_errors=True)

# 2. Copy whatsapp_service to temp build folder excluding sessions/logs
print("\nPreparing backend files for packaging...")
os.makedirs(build_temp_dir, exist_ok=True)
for item in os.listdir(whatsapp_service_dir):
    s = os.path.join(whatsapp_service_dir, item)
    d = os.path.join(build_temp_dir, item)
    
    # Exclude credentials session and temp logs
    if item in ["auth_info", "node_service.log", ".git", ".github", "node_service.log.old"]:
        print(f"Excluding: {item}")
        continue
        
    if os.path.isdir(s):
        shutil.copytree(s, d, dirs_exist_ok=True)
    else:
        shutil.copy2(s, d)

# 3. Locate node.exe
node_exe_path = r"C:\Program Files\nodejs\node.exe"
if not os.path.exists(node_exe_path):
    # Try finding node in path
    node_lookup = shutil.which("node")
    if node_lookup:
        node_exe_path = node_lookup
    else:
        print("ERROR: node.exe not found. Make sure Node.js is installed.")
        sys.exit(1)
print(f"Using node binary: {node_exe_path}")

# 4. Locate customtkinter path for assets hook
import customtkinter
ctk_path = os.path.dirname(customtkinter.__file__)
print(f"CustomTkinter package path: {ctk_path}")

# 5. Run PyInstaller
pyinstaller_cmd = [
    "pyinstaller",
    "--noconfirm",
    "--onedir",          # Packaging as a folder is much faster to load on other PCs
    "--windowed",         # Don't show terminal prompt for python app
    "--name=WhatsAppBulkSender",
    f"--add-data={node_exe_path};.",
    f"--add-data={build_temp_dir};whatsapp_service",
    f"--add-data={ctk_path};customtkinter",
    "app.py"
]

print("\nRunning PyInstaller...")
try:
    # Run PyInstaller from the python_app directory
    result = subprocess.run(pyinstaller_cmd, cwd=python_app_dir, shell=True, check=True)
    print("\nPyInstaller packaging completed successfully!")
    
    # Copy final output or show path
    dist_path = os.path.join(python_app_dir, "dist", "WhatsAppBulkSender")
    print(f"\nStandalone application generated successfully at:")
    print(dist_path)
    print("\nYou can zip the 'WhatsAppBulkSender' folder and share it with others!")
    print("They just need to double click 'WhatsAppBulkSender.exe' to run the app.")
    
except subprocess.CalledProcessError as e:
    print(f"\nERROR: PyInstaller failed with exit code {e.returncode}")
finally:
    # 6. Cleanup temp folder
    print("\nCleaning up temporary build files...")
    if os.path.exists(build_temp_dir):
        shutil.rmtree(build_temp_dir, ignore_errors=True)
