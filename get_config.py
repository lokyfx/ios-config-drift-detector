#     IMPORTANT! 
# Note for users: If targeting a newer router/image with modern SSH algorithms,
# you can safely ignore or remove the legacy KEX and host-key workaround below.

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any
import paramiko
from dotenv import load_dotenv
from netmiko import ConnectHandler, NetMikoTimeoutException
from netmiko.exceptions import NetmikoAuthenticationException, NetmikoTimeoutException
from paramiko.kex_group1 import KexGroup1
from paramiko.kex_group14 import KexGroup14
import yaml
import subprocess
import time
from datetime import datetime


BASE_DIR = Path(__file__).resolve().parent
CONFIG_OUT = BASE_DIR / "snapshots"



def get_inventory_path() -> Path:
    env_path = os.getenv("INVENTORY_FILE")
    if env_path:
        path = Path(env_path)
        return path if path.is_absolute() else BASE_DIR / path
    return BASE_DIR / "inventory" / "inventory.yaml"

# Safely remove if requirements are met in the above section (from *** to ***)
# ***
# Map legacy SHA-1 KEX names to Paramiko KEX classes
kex_engines = {
    "diffie-hellman-group14-sha1": KexGroup14,
    "diffie-hellman-group1-sha1": KexGroup1,
}

for kex_name, kex_cls in kex_engines.items():
    # Add KEX implementation to Paramiko's registry
    if kex_name not in paramiko.Transport._kex_info:
        paramiko.Transport._kex_info = {
            **paramiko.Transport._kex_info,
            kex_name: kex_cls,
        }
    # Add KEX algorithm to client offer list
    if kex_name not in paramiko.Transport._preferred_kex:
        paramiko.Transport._preferred_kex = (
            *paramiko.Transport._preferred_kex,
            kex_name,
        )

# Allow legacy ssh-rsa host keys
for key_alg in ("ssh-rsa",):
    if key_alg not in paramiko.Transport._preferred_keys:
        paramiko.Transport._preferred_keys = (
            *paramiko.Transport._preferred_keys,
            key_alg,
        )
# Safely remove if requirements are met in the above section
# ***

# Load environment variables from .env
load_dotenv()

@dataclass
class DeviceCreds:
    user: str
    password: str | None = None

#Get all devices from inventory.yaml
def load_inventory(path: str | Path = "inventory.yaml") -> dict[str, dict[str, Any]]:
    inv_path = Path(path)
    if not inv_path.exists():
        raise FileNotFoundError(f"Inventory file not found: {inv_path}")

    data = yaml.safe_load(inv_path.read_text(encoding="utf-8")) or {}
    devices = data.get("devices")
    if not devices:
        raise ValueError(f"No devices found in inventory file: {inv_path}")
    return devices

#Load specific device params and return report ready data
def load_device_params(name: str, dev: dict[str, Any]) -> dict[str, Any]:
    host = dev.get("host")
    if not host:
        raise ValueError(f"Missing 'host' for device: '{name} in inventory.yaml")

    port = int(dev.get("port", 22))
    prefix = (dev.get("env_prefix") or name).upper()

    user = os.getenv(f"{prefix}_USER")
    password = os.getenv(f"{prefix}_PASS")
    secret = os.getenv(f"{prefix}_SECRET")  #Secret is needed

    if not user:
        raise ValueError(f"Missing SSH user in .env: ({prefix}_USER)")
    if not password:
        raise ValueError(f"Missing SSH password in .env: ({prefix}_PASS)")

    device: dict[str, Any] = {
        "device_type": dev.get("device_type", "cisco_ios"),
        "host": host,
        "port": port,
        "username": user,
        "password": password,
    }

    if secret:
        device["secret"] = secret

    return device


def collect_configs() -> list[Path]:
    CONFIG_OUT.mkdir(parents=True, exist_ok=True)
    snapshots: list[Path] = []

    for name, dev in load_inventory(get_inventory_path()).items():
        transport = dev.get("transport", "ssh")

        if transport == "docker_vtysh":
            container = dev["container"]
            result = subprocess.run(
                ["docker", "exec", container, "vtysh", "-c", "show running-config"],
                capture_output=True,
                text=True,
                check=True,
            )
            running_config = result.stdout
        elif transport == "ssh":
            device = load_device_params(name, dev)
            running_config = None
            try:
                with ConnectHandler(**device) as connection:
                    if device.get("secret"):
                        connection.enable()
                    running_config = connection.send_command("show running-config")
            except Exception as exc:
                msg = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
                print(f"[ERR] {name}: {msg}")
                continue

        date = datetime.now().strftime("%Y-%m-%d_%H-%M")
        config_file = CONFIG_OUT / f"{name.upper()}_RUNNING_{date}.cfg"
        config_file.write_text(running_config, encoding="utf-8")
        snapshots.append(config_file)
        print(f"[OK] {name} =======> {Path(config_file).stem}")

    return snapshots


if __name__ == "__main__":
    collect_configs()
