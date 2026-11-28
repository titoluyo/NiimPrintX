#!/usr/bin/env python3
"""
Sample script: Generate and print QR code to Niimbot printer

This script demonstrates how to generate a QR code and print it.
Requires: pip install qrcode[pil]
"""

import sys
import os
import asyncio
import argparse

# Add parent directory to path to import NiimPrintX
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    import qrcode
except ImportError:
    print("Error: qrcode library not installed.")
    print("Install it with: pip install qrcode[pil]")
    sys.exit(1)

from NiimPrintX.nimmy.bluetooth import find_device
from NiimPrintX.nimmy.printer import PrinterClient


def create_qr_code(data, size=200, border=2):
    """
    Create a QR code image
    
    Args:
        data: Data to encode in QR code
        size: Size of QR code in pixels
        border: Border size (number of boxes)
    
    Returns:
        PIL Image object
    """
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=border,
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Resize if needed
    if size:
        img = img.resize((size, size))
    
    return img


async def print_qr_code(data, model='b1', density=3, quantity=1, size=200):
    """
    Generate and print a QR code
    
    Args:
        data: Data to encode (URL, text, etc.)
        model: Printer model
        density: Print density
        quantity: Number of copies
        size: QR code size in pixels
    """
    try:
        # Adjust size based on printer model
        if model in ("b1", "b18", "b21"):
            max_width = 384
        else:
            max_width = 240
        
        if size > max_width:
            size = max_width
            print(f"QR code size adjusted to {size} pixels for {model} model")
        
        # Generate QR code
        print(f"Generating QR code for: {data}")
        qr_image = create_qr_code(data, size=size)
        print(f"QR code generated: {qr_image.width}x{qr_image.height}")
        
        # Find and connect to printer
        print(f"Searching for printer model: {model}")
        device = await find_device(model)
        print(f"Found device: {device.name} at {device.address}")
        
        printer = PrinterClient(device)
        print("Connecting to printer...")
        if await printer.connect():
            print("Connected! Printing QR code...")
            
            await printer.print_image(
                qr_image,
                density=density,
                quantity=quantity
            )
            
            print("Print job completed!")
            await printer.disconnect()
        else:
            print("Failed to connect to printer")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate and print QR code")
    parser.add_argument("-d", "--data",
                       required=True,
                       help="Data to encode in QR code (URL, text, etc.)")
    parser.add_argument("-m", "--model",
                       choices=["b1", "b18", "b21", "d11", "d110"],
                       default="b1",
                       help="Printer model")
    parser.add_argument("--density",
                       type=int,
                       choices=range(1, 6),
                       default=3,
                       help="Print density (1-5)")
    parser.add_argument("-n", "--quantity",
                       type=int,
                       default=1,
                       help="Number of copies")
    parser.add_argument("-s", "--size",
                       type=int,
                       default=200,
                       help="QR code size in pixels")
    
    args = parser.parse_args()
    
    asyncio.run(print_qr_code(
        data=args.data,
        model=args.model,
        density=args.density,
        quantity=args.quantity,
        size=args.size
    ))


