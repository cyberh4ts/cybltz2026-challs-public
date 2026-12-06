# Laptop solver for the BLE step (also handy for organisers to test the badge).
# Needs Bluetooth and bleak: uv run --with bleak sol/solve.py
import asyncio

from bleak import BleakClient, BleakScanner

NAME = "relay-67"
CHAR = "d74dff66-49eb-441d-acd6-f81d79ce4fc2"
ANSWER = NAME  # its name, also the old handle's subdomain


async def main():
    device = await BleakScanner.find_device_by_name(NAME, timeout=15)
    if device is None:
        raise SystemExit(f"{NAME} not found, move closer")
    async with BleakClient(device) as client:
        print((await client.read_gatt_char(CHAR)).decode())
        await client.write_gatt_char(CHAR, ANSWER.encode(), response=True)
        print((await client.read_gatt_char(CHAR)).decode())


asyncio.run(main())
