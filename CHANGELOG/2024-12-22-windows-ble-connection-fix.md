# Windows BLE Connection Fix - December 22, 2024

## Summary
Fixed critical Bluetooth Low Energy (BLE) connection issues on Windows that prevented the CLI from connecting to Niimbot printers. The printer was being detected (causing a beep) but the connection was failing due to how Bleak library returns connection status on Windows.

## Problem
When running `py -m NiimPrintX.cli info -m b1` on Windows, the following issues occurred:
1. **Connection Failure**: The printer would beep (indicating detection) but connection would fail with "Failed to connect to printer"
2. **Cryptic Error Messages**: Initial error was `invalid literal for int() with base 16: '0000None00001000800000805f9b34fb'` which was misleading
3. **Missing Dependencies**: Several Python packages were missing from the environment

## Root Cause
On Windows, the `BleakClient.connect()` method can return `None` even when the connection is actually successful. The code was checking the return value instead of verifying the actual connection state using the `is_connected` property.

## Changes Made

### 1. Fixed BLE Connection Verification (`NiimPrintX/nimmy/bluetooth.py`)
**File**: `NiimPrintX/nimmy/bluetooth.py`
**Lines**: 52-76

**Before**:
```python
async def connect(self, address):
    if self.client is None:
        self.client = BleakClient(address)
    if not self.client.is_connected:
        return await self.client.connect()  # Returns None on Windows
    return False
```

**After**:
```python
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
            is_connected = self.client.is_connected  # ← KEY FIX
            logger.info(f"Connection verified - is_connected: {is_connected}")
            
            if is_connected:
                logger.info(f"Successfully connected to {address}")
                return True
            else:
                logger.error(f"Failed to connect to {address} - connection not established")
                return False
        else:
            logger.info(f"Already connected to {address}")
            return True
    except Exception as e:
        logger.error(f"Exception during BLE connection: {e}")
        import traceback
        logger.debug(traceback.format_exc())
        return False
```

**Key Fix**: Changed from checking `result` (which can be `None`) to checking `self.client.is_connected` property after a small delay.

### 2. Improved Error Handling in `send_command` (`NiimPrintX/nimmy/printer.py`)
**File**: `NiimPrintX/nimmy/printer.py`
**Lines**: 87-125

**Changes**:
- Added explicit `None` return on errors (timeout, BLEException, general exceptions)
- Added check to ensure `char_uuid` is set before sending commands
- Clear notification data and event before each command to prevent race conditions
- Validate notification data before parsing
- Added small delay after starting notifications (Windows BLE quirk)

**Before**:
```python
async def send_command(self, request_code, data, timeout=10):
    try:
        # ... code ...
        return response
    except asyncio.TimeoutError:
        logger.error(f"Timeout occurred...")
    except BLEException as e:
        logger.error(f"An error occurred: {e}")
```

**After**:
```python
async def send_command(self, request_code, data, timeout=10):
    try:
        # ... code ...
        # Clear previous notification data and event before sending new command
        self.notification_data = None
        self.notification_event.clear()
        
        packet = NiimbotPacket(request_code, data)
        await self.transport.start_notification(self.char_uuid, self.notification_handler)
        await asyncio.sleep(0.1)  # Small delay for Windows
        await self.transport.write(packet.to_bytes(), self.char_uuid)
        
        await asyncio.wait_for(self.notification_event.wait(), timeout)
        
        if self.notification_data is None:
            logger.error("Notification received but data is None")
            await self.transport.stop_notification(self.char_uuid)
            return None
            
        response = NiimbotPacket.from_bytes(self.notification_data)
        await self.transport.stop_notification(self.char_uuid)
        return response
    except asyncio.TimeoutError:
        logger.error(f"Timeout occurred...")
        return None  # Explicit return
    except BLEException as e:
        logger.error(f"An error occurred: {e}")
        return None  # Explicit return
    except Exception as e:
        logger.error(f"Unexpected error in send_command: {e}")
        return None  # Explicit return
```

### 3. Enhanced Connection Method (`NiimPrintX/nimmy/printer.py`)
**File**: `NiimPrintX/nimmy/printer.py`
**Lines**: 53-75

**Changes**:
- Added comprehensive error handling with try/except blocks
- Added detailed logging at each step
- Proper exception handling for `PrinterException` and general exceptions

### 4. Improved Characteristic Discovery (`NiimPrintX/nimmy/printer.py`)
**File**: `NiimPrintX/nimmy/printer.py`
**Lines**: 66-105

**Changes**:
- Added validation that BLE client is connected before discovering characteristics
- Added detailed logging of all services and characteristics
- Implemented fallback search with lenient matching (write + notify, without requiring read)
- Better error messages showing all available characteristics when match fails

**Before**:
```python
async def find_characteristics(self):
    # ... code ...
    if not self.char_uuid:
        raise PrinterException("Cannot find bluetooth characteristics.")
```

**After**:
```python
async def find_characteristics(self):
    if not self.transport.client or not self.transport.client.is_connected:
        raise PrinterException("BLE client is not connected. Cannot discover characteristics.")
    
    # ... detailed logging ...
    
    # Try exact match first
    # ... code ...
    
    # Fallback: lenient search (write + notify, read optional)
    # ... code ...
    
    # Detailed error message with all available characteristics
    error_msg = "Cannot find bluetooth characteristics with required properties..."
    raise PrinterException(error_msg)
```

### 5. Enhanced Notification Handler (`NiimPrintX/nimmy/printer.py`)
**File**: `NiimPrintX/nimmy/printer.py`
**Lines**: 129-135

**Changes**:
- Added validation to ignore `None` data in notifications

**Before**:
```python
def notification_handler(self, sender, data):
    logger.trace(f"Notification: {data}")
    self.notification_data = data
    self.notification_event.set()
```

**After**:
```python
def notification_handler(self, sender, data):
    logger.trace(f"Notification: {data}")
    if data is not None:
        self.notification_data = data
        self.notification_event.set()
    else:
        logger.warning("Received None data in notification handler")
```

### 6. Improved `get_info` Error Handling (`NiimPrintX/nimmy/printer.py`)
**File**: `NiimPrintX/nimmy/printer.py`
**Lines**: 203-220

**Changes**:
- Added check for `None` response before accessing `response.data`
- Clear error message when response is `None`

**Before**:
```python
async def get_info(self, key):
    response = await self.send_command(RequestCodeEnum.GET_INFO, bytes((key,)))
    match key:
        case InfoEnum.DEVICESERIAL:
            return response.data.hex()  # Could fail if response is None
```

**After**:
```python
async def get_info(self, key):
    response = await self.send_command(RequestCodeEnum.GET_INFO, bytes((key,)))
    
    if response is None:
        raise PrinterException(f"Failed to get info for key {key}. No response from printer.")
    
    match key:
        case InfoEnum.DEVICESERIAL:
            return response.data.hex()
```

### 7. Enhanced CLI Error Messages (`NiimPrintX/cli/command.py`)
**File**: `NiimPrintX/cli/command.py`
**Lines**: 137-165

**Changes**:
- Added progress messages ("Searching for printer...", "Connecting...", "Connected!")
- Better error categorization (BLEException, PrinterException, general)
- Proper cleanup in `finally` block
- Suggestion to use `-vv` for verbose logging

**Before**:
```python
async def _info(model):
    try:
        device = await find_device(model)
        printer = PrinterClient(device)
        await printer.connect()
        # ... code ...
    except Exception as e:
        logger.debug(f"{e}")
        print_error(e)
```

**After**:
```python
async def _info(model):
    printer = None
    try:
        print_info(f"Searching for printer with model prefix: {model}")
        device = await find_device(model)
        print_success(f"Found device: {device.name} at {device.address}")
        printer = PrinterClient(device)
        
        print_info("Connecting to printer...")
        if not await printer.connect():
            print_error("Failed to connect to printer...")
            print_info("Try running with -vv for more detailed error messages.")
            return
        
        print_success("Connected! Retrieving printer information...")
        # ... code ...
    except BLEException as e:
        print_error(f"Bluetooth error: {e}")
    except PrinterException as e:
        print_error(f"Printer error: {e}")
    except Exception as e:
        print_error(f"Unexpected error: {e}")
    finally:
        if printer:
            try:
                await printer.disconnect()
            except:
                pass
```

### 8. Updated Requirements File (`requirements.txt`)
**File**: `requirements.txt`

**Changes**:
- Reorganized dependencies by category (core, dev, transitive, build, platform-specific)
- Added comments for macOS-specific packages
- Made the file more maintainable and cross-platform friendly

## Testing
After the fix, the command successfully connects and retrieves printer information:
```bash
py -V:3.12 -m NiimPrintX.cli info -m b1
```

**Output**:
```
Niimbot Information
Searching for printer with model prefix: b1
Found device: B1-H606120205 at 06:06:12:66:88:7B
Connecting to printer...
Connected! Retrieving printer information...
Device Serial : 48363036313230323035
Software Version : 13.0
Hardware Version : 12.9
```

## Impact
- ✅ Windows BLE connections now work reliably
- ✅ Better error messages help diagnose issues
- ✅ More robust error handling prevents crashes
- ✅ Improved logging aids debugging
- ✅ Cross-platform compatibility maintained

## Related Issues
- Fixed: Connection failure on Windows despite printer detection
- Fixed: Cryptic hex conversion errors
- Fixed: Missing error handling for None responses
- Fixed: Race conditions in notification handling

## Notes
- The 0.1 second delay after starting notifications is specifically for Windows BLE compatibility
- The connection verification delay (0.1s) allows the connection state to settle before checking
- Characteristic discovery now has a fallback mechanism for printers with slightly different BLE implementations

