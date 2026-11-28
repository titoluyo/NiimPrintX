from tkinter import messagebox

from NiimPrintX.nimmy.bluetooth import find_device
from NiimPrintX.nimmy.printer import PrinterClient

from devtools import debug


class PrinterOperation:
    def __init__(self, config):
        self.config = config
        self.printer = None

    async def printer_connect(self, model):
        try:
            if not model:
                raise ValueError(f"Printer model not selected. Please select a printer model from the dropdown.")
            device = await find_device(model)
            self.printer = PrinterClient(device)
            if await self.printer.connect():
                self.config.printer_connected = True
                return True
            else:
                raise Exception(f"Failed to connect to printer {model}. Make sure the printer is powered on and in range.")
        except Exception as e:
            # Store error message to show in UI thread
            error_msg = str(e) if str(e) else f"Cannot connect to printer {model}."
            # Use root.after to show messagebox in UI thread
            import tkinter.messagebox as mb
            # Note: messagebox should be called from UI thread, but this is async
            # The calling code should handle showing the error
            self.config.printer_connected = False
            raise Exception(error_msg)

    async def printer_disconnect(self):
        try:
            if self.config.printer_connected or self.printer:
                await self.printer.disconnect()
            self.config.printer_connected = False
            self.printer = None
            return True
        except Exception as e:
            self.config.printer_connected = False
            messagebox.showerror("Error", f"{str(e)}.")
            return False

    async def print(self, image, density, quantity):
        try:
            if not self.config.printer_connected or not self.printer:
                await self.printer_connect(self.config.device)

            await self.printer.print_image(image, density, quantity)
            return True
        except Exception as e:
            messagebox.showerror("Error", f"{str(e)}.")
            return False

    async def heartbeat(self):
        try:
            if self.printer:
                hb = await self.printer.heartbeat()
                return True, hb
        except Exception as e:
            # print(f"Error {e}")
            self.printer = None
            return False, {}
