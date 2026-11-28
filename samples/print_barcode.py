#!/usr/bin/env python3
"""
Sample script: Generate and print barcode to Niimbot printer

This script demonstrates how to generate a barcode and print it.
Requires: pip install python-barcode[pil]
"""

import sys
import os
import asyncio
import argparse
from io import BytesIO

# Add parent directory to path to import NiimPrintX
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    import barcode
    from barcode.writer import ImageWriter
except ImportError:
    print("Error: python-barcode library not installed.")
    print("Install it with: pip install python-barcode[pil]")
    sys.exit(1)

from PIL import Image
from NiimPrintX.nimmy.bluetooth import find_device
from NiimPrintX.nimmy.printer import PrinterClient


def create_barcode(data, barcode_type='code128', width=2, height=50):
    """
    Create a barcode image
    
    Args:
        data: Data to encode
        barcode_type: Type of barcode (code128, ean13, etc.)
        width: Bar width
        height: Barcode height in pixels
    
    Returns:
        PIL Image object
    """
    # Create barcode
    code_class = barcode.get_barcode_class(barcode_type)
    code = code_class(data, writer=ImageWriter())
    
    # Save to bytes
    buffer = BytesIO()
    code.write(buffer, options={
        'module_width': width,
        'module_height': height,
        'quiet_zone': 2,
        'font_size': 10,
        'text_distance': 2
    })
    
    # Load as PIL Image
    buffer.seek(0)
    img = Image.open(buffer)
    
    return img


async def print_barcode(data, model='b1', density=3, quantity=1, 
                        barcode_type='code128', height=50):
    """
    Generate and print a barcode
    
    Args:
        data: Data to encode
        model: Printer model
        density: Print density
        quantity: Number of copies
        barcode_type: Type of barcode
        height: Barcode height in pixels
    """
    try:
        # Check max width for model
        if model in ("b1", "b18", "b21"):
            max_width = 384
        else:
            max_width = 240
        
        # Generate barcode
        print(f"Generating {barcode_type} barcode for: {data}")
        barcode_image = create_barcode(data, barcode_type=barcode_type, height=height)
        print(f"Barcode generated: {barcode_image.width}x{barcode_image.height}")
        
        # Resize if too wide
        if barcode_image.width > max_width:
            ratio = max_width / barcode_image.width
            new_height = int(barcode_image.height * ratio)
            barcode_image = barcode_image.resize((max_width, new_height), Image.Resampling.LANCZOS)
            print(f"Resized to fit printer: {barcode_image.width}x{barcode_image.height}")
        
        # Find and connect to printer
        print(f"Searching for printer model: {model}")
        device = await find_device(model)
        print(f"Found device: {device.name} at {device.address}")
        
        printer = PrinterClient(device)
        print("Connecting to printer...")
        if await printer.connect():
            print("Connected! Printing barcode...")
            
            await printer.print_image(
                barcode_image,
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
    parser = argparse.ArgumentParser(description="Generate and print barcode")
    parser.add_argument("-d", "--data",
                       required=True,
                       help="Data to encode in barcode")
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
    parser.add_argument("-t", "--type",
                       dest="barcode_type",
                       default="code128",
                       choices=["code128", "ean13", "ean8", "code39"],
                       help="Barcode type")
    parser.add_argument("--height",
                       type=int,
                       default=50,
                       help="Barcode height in pixels")
    
    args = parser.parse_args()
    
    asyncio.run(print_barcode(
        data=args.data,
        model=args.model,
        density=args.density,
        quantity=args.quantity,
        barcode_type=args.barcode_type,
        height=args.height
    ))


