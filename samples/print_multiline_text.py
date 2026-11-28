#!/usr/bin/env python3
"""
Sample script: Print multiline text to Niimbot printer

This script demonstrates how to create and print multiline text labels.
"""

import sys
import os
from PIL import Image, ImageDraw, ImageFont

# Add parent directory to path to import NiimPrintX
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from NiimPrintX.nimmy.bluetooth import find_device
from NiimPrintX.nimmy.printer import PrinterClient
import asyncio


def create_multiline_text_image(lines, width=240, font_size=20, line_spacing=5, model='d110'):
    """
    Create an image from multiline text
    
    Args:
        lines: List of text lines
        width: Image width in pixels
        font_size: Font size in points
        line_spacing: Spacing between lines in pixels
        model: Printer model
    
    Returns:
        PIL Image object
    """
    # Set max width based on model
    if model in ("b1", "b18", "b21"):
        max_width = 384
    else:
        max_width = 240
    
    if width > max_width:
        width = max_width
    
    # Try to load a font
    try:
        font_paths = [
            "arial.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/System/Library/Fonts/Helvetica.ttc"
        ]
        font = None
        for path in font_paths:
            if os.path.exists(path):
                font = ImageFont.truetype(path, font_size)
                break
        if font is None:
            font = ImageFont.load_default()
    except:
        font = ImageFont.load_default()
    
    # Calculate total height needed
    draw_temp = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    total_height = 0
    line_heights = []
    
    for line in lines:
        bbox = draw_temp.textbbox((0, 0), line, font=font)
        line_height = bbox[3] - bbox[1]
        line_heights.append(line_height)
        total_height += line_height + line_spacing
    
    total_height += line_spacing  # Top padding
    
    # Create image
    img = Image.new('RGB', (width, total_height), color='white')
    draw = ImageDraw.Draw(img)
    
    # Draw each line
    y = line_spacing
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        text_width = bbox[2] - bbox[0]
        
        # Center horizontally
        x = (width - text_width) / 2
        
        draw.text((x, y), line, fill='black', font=font)
        y += line_heights[i] + line_spacing
    
    return img


async def print_multiline_text(lines, model='b1', density=3, quantity=1, font_size=20):
    """
    Print multiline text to Niimbot printer
    
    Args:
        lines: List of text lines to print
        model: Printer model
        density: Print density
        quantity: Number of copies
        font_size: Font size in points
    """
    try:
        # Create multiline text image
        print(f"Creating multiline text image ({len(lines)} lines)...")
        image = create_multiline_text_image(lines, font_size=font_size, model=model)
        print(f"Image created: {image.width}x{image.height}")
        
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
    import argparse
    
    parser = argparse.ArgumentParser(description="Print multiline text to Niimbot printer")
    parser.add_argument("-m", "--model",
                       choices=["b1", "b18", "b21", "d11", "d110"],
                       default="b1",
                       help="Printer model")
    parser.add_argument("-l", "--lines",
                       nargs="+",
                       required=True,
                       help="Text lines to print (separate with spaces, use quotes for spaces)")
    parser.add_argument("-d", "--density",
                       type=int,
                       choices=range(1, 6),
                       default=3,
                       help="Print density (1-5)")
    parser.add_argument("-n", "--quantity",
                       type=int,
                       default=1,
                       help="Number of copies")
    parser.add_argument("-s", "--font-size",
                       type=int,
                       default=20,
                       help="Font size in points")
    
    args = parser.parse_args()
    
    asyncio.run(print_multiline_text(
        lines=args.lines,
        model=args.model,
        density=args.density,
        quantity=args.quantity,
        font_size=args.font_size
    ))


