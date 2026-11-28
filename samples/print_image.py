#!/usr/bin/env python3
"""
Sample script: Print an image file to Niimbot printer

This script demonstrates how to print an image with various options.
"""

import sys
import os
import asyncio
import argparse

# Add parent directory to path to import NiimPrintX
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from PIL import Image
from NiimPrintX.nimmy.bluetooth import find_device
from NiimPrintX.nimmy.printer import PrinterClient


async def print_image(image_path, model='b1', density=3, quantity=1, 
                     rotate=0, vertical_offset=0, horizontal_offset=0):
    """
    Print an image to Niimbot printer
    
    Args:
        image_path: Path to image file
        model: Printer model (b1, b18, b21, d11, d110)
        density: Print density (1-5)
        quantity: Number of copies
        rotate: Rotation in degrees (0, 90, 180, 270)
        vertical_offset: Vertical offset in pixels
        horizontal_offset: Horizontal offset in pixels
    """
    try:
        # Validate image exists
        if not os.path.exists(image_path):
            print(f"Error: Image file not found: {image_path}")
            return
        
        # Load and validate image
        image = Image.open(image_path)
        print(f"Loaded image: {image_path} ({image.width}x{image.height})")
        
        # Check max width for model
        if model in ("b1", "b18", "b21"):
            max_width = 384
        else:
            max_width = 240
        
        if image.width > max_width:
            print(f"Warning: Image width ({image.width}) exceeds max for {model} ({max_width})")
            print(f"Resizing to fit...")
            ratio = max_width / image.width
            new_height = int(image.height * ratio)
            image = image.resize((max_width, new_height), Image.Resampling.LANCZOS)
        
        # Apply rotation if needed
        if rotate != 0:
            # PIL rotates counterclockwise, so negate
            image = image.rotate(-rotate, expand=True)
            print(f"Rotated image: {rotate} degrees")
        
        # Find and connect to printer
        print(f"Searching for printer model: {model}")
        device = await find_device(model)
        print(f"Found device: {device.name} at {device.address}")
        
        printer = PrinterClient(device)
        print("Connecting to printer...")
        if await printer.connect():
            print("Connected! Printing...")
            
            await printer.print_image(
                image,
                density=density,
                quantity=quantity,
                vertical_offset=vertical_offset,
                horizontal_offset=horizontal_offset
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
    parser = argparse.ArgumentParser(description="Print image to Niimbot printer")
    parser.add_argument("-i", "--image",
                       required=True,
                       help="Path to image file")
    parser.add_argument("-m", "--model",
                       choices=["b1", "b18", "b21", "d11", "d110"],
                       default="b1",
                       help="Printer model")
    parser.add_argument("-d", "--density",
                       type=int,
                       choices=range(1, 6),
                       default=3,
                       help="Print density (1-5)")
    parser.add_argument("-n", "--quantity",
                       type=int,
                       default=1,
                       help="Number of copies")
    parser.add_argument("-r", "--rotate",
                       type=int,
                       choices=[0, 90, 180, 270],
                       default=0,
                       help="Rotation in degrees (clockwise)")
    parser.add_argument("--vo", "--vertical-offset",
                       type=int,
                       default=0,
                       dest="vertical_offset",
                       help="Vertical offset in pixels")
    parser.add_argument("--ho", "--horizontal-offset",
                       type=int,
                       default=0,
                       dest="horizontal_offset",
                       help="Horizontal offset in pixels")
    
    args = parser.parse_args()
    
    asyncio.run(print_image(
        image_path=args.image,
        model=args.model,
        density=args.density,
        quantity=args.quantity,
        rotate=args.rotate,
        vertical_offset=args.vertical_offset,
        horizontal_offset=args.horizontal_offset
    ))


