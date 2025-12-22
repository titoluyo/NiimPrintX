import asyncio
from bleak import BleakClient, BleakScanner

from .exception import BLEException
from .logger_config import get_logger

logger = get_logger()


async def find_device(device_name_prefix=None):
    devices = await BleakScanner.discover()
    for device in devices:
        if device.name and device.name.lower().startswith(device_name_prefix.lower()):
            return device
    raise BLEException(f"Failed to find device {device_name_prefix}")


async def scan_devices(device_name=None):
    print("Scanning for devices...")
    devices = await BleakScanner.discover()
    for device in devices:
        if device_name:
            if device.name and device_name.lower() in device.name.lower():
                print(f"Found device: {device.name} at {device.address}")
                return device
        else:
            print(f"Found device: {device.name} at {device.address}")
    return None


class BLETransport:
    def __init__(self, address=None):
        self.address = address
        self.client = None

    async def __aenter__(self):
        # Automatically connect if address is provided during initialization
        if self.address:
            self.client = BleakClient(self.address)
            if await self.client.connect():
                logger.info(f"Connected to {self.address}")
                return self
            else:
                raise BLEException(f"Failed to connect to the BLE device at {self.address}")
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.disconnect()
            logger.info("Disconnected.")

    async def connect(self, address):
        try:
            if self.client is None:
                logger.info(f"Creating new BleakClient for address {address}")
                self.client = BleakClient(address)
            if not self.client.is_connected:
                logger.info(f"Connecting to BLE device at {address}...")
                result = await self.client.connect()
                logger.info(f"Connection result: {result}")
                
                # Check if actually connected (Bleak can return None on Windows)
                # Verify connection by checking is_connected property
                await asyncio.sleep(0.1)  # Small delay to let connection settle
                is_connected = self.client.is_connected
                logger.info(f"Connection verified - is_connected: {is_connected}")
                
                if is_connected:
                    logger.info(f"Successfully connected to {address}")
                    return True
                else:
                    logger.error(f"Failed to connect to {address} - connection not established")
                    return False
            else:
                logger.info(f"Already connected to {address}")
                return True  # Already connected, return True
        except Exception as e:
            logger.error(f"Exception during BLE connection: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            return False

    async def disconnect(self):
        if self.client and self.client.is_connected:
            await self.client.disconnect()

    async def write(self, data, char_uuid):
        if self.client and self.client.is_connected:
            await self.client.write_gatt_char(char_uuid, data)
        else:
            raise BLEException("BLE client is not connected.")

    async def start_notification(self, char_uuid, handler):
        if self.client and self.client.is_connected:
            await self.client.start_notify(char_uuid, handler)
        else:
            raise BLEException("BLE client is not connected.")

    async def stop_notification(self, char_uuid):
        if self.client and self.client.is_connected:
            await self.client.stop_notify(char_uuid)
        else:
            raise BLEException("BLE client is not connected.")
