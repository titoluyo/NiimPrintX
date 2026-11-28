import enum
import asyncio
import struct
import math
from PIL import Image, ImageOps
from .exception import BLEException, PrinterException
from .bluetooth import BLETransport
from .logger_config import get_logger
from .packet import NiimbotPacket, packet_to_int

from devtools import debug

logger = get_logger()


class InfoEnum(enum.IntEnum):
    DENSITY = 1
    PRINTSPEED = 2
    LABELTYPE = 3
    LANGUAGETYPE = 6
    AUTOSHUTDOWNTIME = 7
    DEVICETYPE = 8
    SOFTVERSION = 9
    BATTERY = 10
    DEVICESERIAL = 11
    HARDVERSION = 12


class RequestCodeEnum(enum.IntEnum):
    GET_INFO = 64  # 0x40
    GET_RFID = 26  # 0x1A
    HEARTBEAT = 220  # 0xDC
    SET_LABEL_TYPE = 35  # 0x23
    SET_LABEL_DENSITY = 33  # 0x21
    START_PRINT = 1  # 0x01
    END_PRINT = 243  # 0xF3
    START_PAGE_PRINT = 3  # 0x03
    END_PAGE_PRINT = 227  # 0xE3
    ALLOW_PRINT_CLEAR = 32  # 0x20
    SET_DIMENSION = 19  # 0x13
    SET_QUANTITY = 21  # 0x15
    GET_PRINT_STATUS = 163  # 0xA3


class PrinterClient:
    def __init__(self, device):
        self.char_uuid = None
        self.device = device
        self.transport = BLETransport()
        self.notification_event = asyncio.Event()
        self.notification_data = None

    async def connect(self):
        try:
            logger.info(f"Attempting to connect to {self.device.name} at {self.device.address}")
            connected = await self.transport.connect(self.device.address)
            if connected:
                logger.info(f"BLE transport connected to {self.device.name}")
                if not self.char_uuid:
                    logger.info("Discovering Bluetooth characteristics...")
                    await self.find_characteristics()
                    logger.info(f"Found characteristic: {self.char_uuid}")
                logger.info(f"Successfully connected to {self.device.name}")
                return True
            else:
                logger.error(f"Connection failed - transport.connect returned False")
                return False
        except PrinterException as e:
            logger.error(f"Connection failed - {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error during connection: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            return False

    async def disconnect(self):
        await self.transport.disconnect()
        logger.info(f"Printer {self.device.name} disconnected.")

    async def find_characteristics(self):
        if not self.transport.client or not self.transport.client.is_connected:
            raise PrinterException("BLE client is not connected. Cannot discover characteristics.")
        
        services = {}
        logger.debug("Enumerating BLE services and characteristics...")
        for service in self.transport.client.services:
            s = []
            for char in service.characteristics:
                char_info = {
                    "id": char.uuid,
                    "handle": char.handle,
                    "properties": char.properties
                }
                s.append(char_info)
                logger.debug(f"Service {service.uuid}: Characteristic {char.uuid} with properties {char.properties}")

            services[service.uuid] = s

        # Try to find the characteristic with the required properties
        for service_id, characteristics in services.items():
            if len(characteristics) == 1:  # Check if there's exactly one characteristic
                props = characteristics[0]['properties']
                if 'read' in props and 'write-without-response' in props and 'notify' in props:
                    self.char_uuid = characteristics[0]['id']
                    logger.info(f"Found matching characteristic {self.char_uuid} in service {service_id}")
                    return
        
        # If not found with exact match, try a more lenient search
        logger.warning("Exact characteristic match not found, trying lenient search...")
        for service_id, characteristics in services.items():
            for char in characteristics:
                props = char['properties']
                # Check if it has at least write and notify (read might not be required)
                if 'write-without-response' in props and 'notify' in props:
                    self.char_uuid = char['id']
                    logger.info(f"Found characteristic {self.char_uuid} in service {service_id} (lenient match)")
                    return
        
        # If still not found, raise exception with details
        all_chars = []
        for service_id, characteristics in services.items():
            for char in characteristics:
                all_chars.append(f"  Service {service_id}: {char['id']} - Properties: {char['properties']}")
        
        error_msg = "Cannot find bluetooth characteristics with required properties (read, write-without-response, notify).\n"
        error_msg += "Available characteristics:\n" + "\n".join(all_chars) if all_chars else "No characteristics found."
        raise PrinterException(error_msg)

    async def send_command(self, request_code, data, timeout=10):
        try:
            if not self.transport.client or not self.transport.client.is_connected:
                await self.connect()
            if not self.char_uuid:
                raise PrinterException("Bluetooth characteristics not found. Cannot send command.")
            
            # Clear previous notification data and event before sending new command
            self.notification_data = None
            self.notification_event.clear()
            
            packet = NiimbotPacket(request_code, data)
            await self.transport.start_notification(self.char_uuid, self.notification_handler)
            # Small delay to ensure notification is properly set up (especially on Windows)
            await asyncio.sleep(0.1)
            await self.transport.write(packet.to_bytes(), self.char_uuid)
            logger.debug(f"Printer command sent - {RequestCodeEnum(request_code).name}")
            
            # Wait for notification response
            await asyncio.wait_for(self.notification_event.wait(), timeout)
            
            if self.notification_data is None:
                logger.error("Notification received but data is None")
                await self.transport.stop_notification(self.char_uuid)
                return None
                
            response = NiimbotPacket.from_bytes(self.notification_data)
            await self.transport.stop_notification(self.char_uuid)
            return response
        except asyncio.TimeoutError:
            logger.error(f"Timeout occurred for request {RequestCodeEnum(request_code).name}")
            return None
        except BLEException as e:
            logger.error(f"An error occurred: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error in send_command: {e}")
            return None

    async def write_raw(self, data):
        try:
            if not self.transport.client or not self.transport.client.is_connected:
                await self.connect()
            await self.transport.write(data.to_bytes(), self.char_uuid)
        except BLEException as e:
            logger.error(f"An error occurred: {e}")

    async def write_no_notify(self, request_code, data):
        try:
            if not self.transport.client or not self.transport.client.is_connected:
                await self.connect()
            packet = NiimbotPacket(request_code, data)
            await self.transport.write(packet.to_bytes(), self.char_uuid)
        except BLEException as e:
            logger.error(f"An error occurred: {e}")

    def notification_handler(self, sender, data):
        # print(f"Notification from {sender}: {data}")
        logger.trace(f"Notification: {data}")
        if data is not None:
            self.notification_data = data
            self.notification_event.set()
        else:
            logger.warning("Received None data in notification handler")

    async def print_image(self, image: Image, density: int = 3, quantity: int = 1, vertical_offset= 0,
                          horizontal_offset = 0):
        await self.set_label_density(density)
        await self.set_label_type(1)
        await self.start_print()
        await self.start_page_print()
        await self.set_dimension(image.height, image.width)
        await self.set_quantity(quantity)

        for pkt in self._encode_image(image, vertical_offset, horizontal_offset):
            # Send each line and wait for a response or status check
            await self.write_raw(pkt)
            # Adding a short delay or status check here can help manage buffer issues
            await asyncio.sleep(0.01)  # Adjust the delay as needed based on printer feedback

        while not await self.end_page_print():
            await asyncio.sleep(0.05)

        # Wait for print to complete with timeout and error handling
        max_wait_time = 30  # Maximum 30 seconds to wait
        wait_time = 0
        last_status = None
        stable_count = 0  # Count how many times we get the same status
        
        while wait_time < max_wait_time:
            try:
                status = await self.get_print_status()
                current_page = status.get('page', 0) if status else 0
                
                # Check if we've printed enough pages
                if current_page >= quantity:
                    logger.info(f"Print completed: {current_page} pages printed (requested {quantity})")
                    break
                
                # Check if status is stable (same page number multiple times)
                # This indicates printing is complete even if page count doesn't match
                if last_status == current_page:
                    stable_count += 1
                    if stable_count >= 3:  # Same status 3 times in a row (1.5 seconds)
                        logger.info(f"Print status stable at {current_page} pages, assuming completion")
                        break
                else:
                    stable_count = 0
                    last_status = current_page
                    
            except Exception as e:
                logger.warning(f"Error checking print status: {e}. Continuing to wait...")
                stable_count = 0  # Reset on error
            
            await asyncio.sleep(0.5)
            wait_time += 0.5
        
        if wait_time >= max_wait_time:
            logger.warning("Print status check timed out, but print may have completed")

        await self.end_print()

    def _encode_image(self, image: Image, vertical_offset=0, horizontal_offset=0):
        # Convert the image to monochrome
        # First convert to grayscale (L mode) - handles RGB, RGBA, etc.
        gray = image.convert("L")
        logger.debug(f"Original image: {image.width}x{image.height}, mode: {image.mode} -> Grayscale: {gray.width}x{gray.height}")
        
        # Convert to 1-bit: 0=black, 1=white
        # Try WITHOUT inversion first - if printer expects black pixels to print
        img = gray.convert("1")
        
        logger.debug(f"Encoded image size: {img.width}x{img.height}, mode: {img.mode}")

        # Apply horizontal offset
        if horizontal_offset > 0:
            img = ImageOps.expand(img, border=(horizontal_offset, 0, 0, 0), fill=1)
        else:
            img = img.crop((-horizontal_offset, 0, img.width, img.height))

        # Add vertical padding for vertical offset
        img = ImageOps.expand(img, border=(0, vertical_offset, 0, 0), fill=1)
        
        # Ensure width is multiple of 8 for proper byte alignment
        width_remainder = img.width % 8
        if width_remainder != 0:
            padding_width = 8 - width_remainder
            img = ImageOps.expand(img, border=(0, 0, padding_width, 0), fill=1)
            logger.debug(f"Padded width from {img.width - padding_width} to {img.width} (multiple of 8)")
        
        # Ensure minimum height - some printers need a minimum height
        min_height = 20
        if img.height < min_height:
            logger.debug(f"Image height {img.height} is less than minimum {min_height}, padding")
            padding_needed = min_height - img.height
            img = ImageOps.expand(img, border=(0, 0, 0, padding_needed), fill=1)

        # Count pixels for debugging
        # Note: In PIL 1-bit mode, getpixel() returns 0 or 255, not 0 or 1!
        total_pixels = img.width * img.height
        white_pixels = sum(1 for y in range(img.height) for x in range(img.width) if img.getpixel((x, y)) != 0)
        logger.debug(f"Encoded image: {white_pixels} white pixels (to print) out of {total_pixels} total ({100*white_pixels/total_pixels:.1f}%)")

        for y in range(img.height):
            line_data = [img.getpixel((x, y)) for x in range(img.width)]
            # In PIL 1-bit mode: 0 = black, 255 = white
            # Try: black pixel (0) = print = "1", white pixel (255) = don't print = "0"
            # (opposite of previous logic - testing if printer expects black to print)
            line_data = "".join("1" if pix == 0 else "0" for pix in line_data)
            
            # Pad to multiple of 8 bits for byte alignment
            padding = (8 - len(line_data) % 8) % 8
            line_data = line_data + "0" * padding
            
            # Convert binary string to bytes
            # Try MSB first (big-endian) - if this doesn't work, we may need LSB first
            num_bytes = len(line_data) // 8
            line_data_bytes = bytearray()
            for i in range(num_bytes):
                byte_str = line_data[i*8:(i+1)*8]
                # MSB first (standard big-endian)
                byte_value = int(byte_str, 2)
                line_data_bytes.append(byte_value)
            
            counts = (0, 0, 0)  # It seems like you can always send zeros
            header = struct.pack(">H3BB", y, *counts, 1)
            pkt = NiimbotPacket(0x85, header + bytes(line_data_bytes))
            yield pkt

    async def get_info(self, key):
        response = await self.send_command(RequestCodeEnum.GET_INFO, bytes((key,)))
        
        if response is None:
            raise PrinterException(f"Failed to get info for key {key}. No response from printer.")

        match key:
            case InfoEnum.DEVICESERIAL:
                return response.data.hex()
            case InfoEnum.SOFTVERSION:
                return packet_to_int(response) / 100
            case InfoEnum.HARDVERSION:
                return packet_to_int(response) / 100
            case _:
                return packet_to_int(response)

        return None

    async def get_rfid(self):
        packet = await self.send_command(RequestCodeEnum.GET_RFID, b"\x01")
        data = packet.data

        if data[0] == 0:
            return None
        uuid = data[0:8].hex()
        idx = 8

        barcode_len = data[idx]
        idx += 1
        barcode = data[idx: idx + barcode_len].decode()

        idx += barcode_len
        serial_len = data[idx]
        idx += 1
        serial = data[idx: idx + serial_len].decode()

        idx += serial_len
        total_len, used_len, type_ = struct.unpack(">HHB", data[idx:])
        return {
            "uuid": uuid,
            "barcode": barcode,
            "serial": serial,
            "used_len": used_len,
            "total_len": total_len,
            "type": type_,
        }

    async def heartbeat(self):
        packet = await self.send_command(RequestCodeEnum.HEARTBEAT, b"\x01")
        closing_state = None
        power_level = None
        paper_state = None
        rfid_read_state = None

        match len(packet.data):
            case 20:
                paper_state = packet.data[18]
                rfid_read_state = packet.data[19]
            case 13:
                closing_state = packet.data[9]
                power_level = packet.data[10]
                paper_state = packet.data[11]
                rfid_read_state = packet.data[12]
            case 19:
                closing_state = packet.data[15]
                power_level = packet.data[16]
                paper_state = packet.data[17]
                rfid_read_state = packet.data[18]
            case 10:
                closing_state = packet.data[8]
                power_level = packet.data[9]
                rfid_read_state = packet.data[8]
            case 9:
                closing_state = packet.data[8]

        return {
            "closing_state": closing_state,
            "power_level": power_level,
            "paper_state": paper_state,
            "rfid_read_state": rfid_read_state,
        }

    async def set_label_type(self, n):
        assert 1 <= n <= 3
        packet = await self.send_command(RequestCodeEnum.SET_LABEL_TYPE, bytes((n,)))
        return bool(packet.data[0])

    async def set_label_density(self, n):
        assert 1 <= n <= 5  # B21 has 5 levels, not sure for D11
        packet = await self.send_command(RequestCodeEnum.SET_LABEL_DENSITY, bytes((n,)))
        return bool(packet.data[0])

    async def start_print(self):
        packet = await self.send_command(RequestCodeEnum.START_PRINT, b"\x01")
        return bool(packet.data[0])

    async def end_print(self):
        packet = await self.send_command(RequestCodeEnum.END_PRINT, b"\x01")
        return bool(packet.data[0])

    async def start_page_print(self):
        packet = await self.send_command(RequestCodeEnum.START_PAGE_PRINT, b"\x01")
        return bool(packet.data[0])

    async def end_page_print(self):
        packet = await self.send_command(RequestCodeEnum.END_PAGE_PRINT, b"\x01")
        return bool(packet.data[0])

    async def allow_print_clear(self):
        packet = await self.send_command(RequestCodeEnum.ALLOW_PRINT_CLEAR, b"\x01")
        return bool(packet.data[0])

    async def set_dimension(self, w, h):
        packet = await self.send_command(
            RequestCodeEnum.SET_DIMENSION, struct.pack(">HH", w, h)
        )
        return bool(packet.data[0])

    async def set_quantity(self, n):
        packet = await self.send_command(RequestCodeEnum.SET_QUANTITY, struct.pack(">H", n))
        return bool(packet.data[0])

    async def get_print_status(self):
        packet = await self.send_command(RequestCodeEnum.GET_PRINT_STATUS, b"\x01")
        
        if packet is None:
            logger.warning("No response from printer for print status")
            return {"page": 0, "progress1": 0, "progress2": 0}
        
        # Handle different response lengths - printer may return more than 4 bytes
        if len(packet.data) < 2:
            logger.warning(f"Print status response too short: {len(packet.data)} bytes. Data: {packet.data.hex()}")
            return {"page": 0, "progress1": 0, "progress2": 0}
        
        try:
            # Extract page number from first 2 bytes (big-endian unsigned short)
            page = struct.unpack(">H", packet.data[:2])[0]
            
            # Try to extract progress values if we have enough data
            if len(packet.data) >= 4:
                progress1 = packet.data[2] if len(packet.data) > 2 else 0
                progress2 = packet.data[3] if len(packet.data) > 3 else 0
            else:
                progress1 = 0
                progress2 = 0
            
            return {"page": page, "progress1": progress1, "progress2": progress2}
        except struct.error as e:
            logger.error(f"Error unpacking print status: {e}. Data: {packet.data.hex()}")
            return {"page": 0, "progress1": 0, "progress2": 0}

    def __del__(self):
        if self.transport.client.is_connected:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(self.disconnect())
            else:
                loop.run_until_complete(self.disconnect())
