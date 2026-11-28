#!/usr/bin/env python3
"""
Sample script: Print text to Niimbot printer

This script demonstrates how to convert text to an image and print it.
"""

import sys
import os
from PIL import Image, ImageDraw, ImageFont

# Add parent directory to path to import NiimPrintX
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from NiimPrintX.nimmy.bluetooth import find_device
from NiimPrintX.nimmy.printer import PrinterClient
import asyncio


def create_text_image(text, width=240, font_size=24, output='text.png', model='d110'):
    """
    Create an image from text
    
    Args:
        text: Text to render
        width: Image width in pixels (240 for D11/D110, 384 for B1/B18/B21)
        font_size: Font size in points
        output: Output filename
        model: Printer model to determine max width
    
    Returns:
        Path to created image file
    """
    # Set max width based on model
    if model in ("b1", "b18", "b21"):
        max_width = 384
    else:
        max_width = 240
    
    if width > max_width:
        width = max_width
    
    # Try to load a nice font, fallback to default
    try:
        # Try common font paths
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
    
    # Create a temporary image to measure text size
    temp_img = Image.new('RGB', (width, 100), color='white')
    temp_draw = ImageDraw.Draw(temp_img)
    
    # Get text bounding box - use anchor='lt' for left-top alignment
    bbox = temp_draw.textbbox((0, 0), text, font=font, anchor='lt')
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    
    # Use full printer width for proper alignment (printer expects full width)
    # Add padding for height
    padding = 10
    actual_width = max_width  # Use full printer width
    actual_height = text_height + padding * 2
    
    # Ensure minimum height
    actual_height = max(actual_height, 50)
    
    # Create final image with white background (RGB mode, not RGBA) at full printer width
    img = Image.new('RGB', (actual_width, actual_height), color='white')
    draw = ImageDraw.Draw(img)
    
    # Center the text horizontally in the full-width image
    x = (actual_width - text_width) / 2
    y = (actual_height - text_height) / 2
    
    # Draw text in black
    draw.text((x, y), text, fill='black', font=font, anchor='lt')
    
    # Convert to RGB if it's not already (remove alpha channel if present)
    if img.mode != 'RGB':
        rgb_img = Image.new('RGB', img.size, (255, 255, 255))
        rgb_img.paste(img, mask=img.split()[3] if img.mode == 'RGBA' else None)
        img = rgb_img
    
    # Note: RGB mode is fine for B&W images (black=(0,0,0), white=(255,255,255))
    # The printer code will convert RGB -> grayscale -> 1-bit during encoding
    
    # Save image
    img.save(output, 'PNG')
    print(f"Created text image: {output} ({img.width}x{img.height} pixels, mode: {img.mode})")
    return output


async def print_text(text, model='b1', density=3, quantity=1, font_size=24):
    """
    Print text to Niimbot printer
    
    Args:
        text: Text to print
        model: Printer model (b1, b18, b21, d11, d110)
        density: Print density (1-5)
        quantity: Number of copies
        font_size: Font size in points
    """
    try:
        # Create text image
        image_file = create_text_image(text, font_size=font_size, model=model)
        
        # Load and verify the image
        from PIL import Image, ImageOps
        image = Image.open(image_file)
        print(f"Image loaded: {image.width}x{image.height} pixels, mode: {image.mode}")
        
        # Verify image has content (not all white)
        if image.mode == 'RGB':
            # Check if there are any non-white pixels
            pixels = list(image.getdata())
            black_pixels = sum(1 for p in pixels if p != (255, 255, 255))
            print(f"Image contains {black_pixels} non-white pixels out of {len(pixels)} total")
            if black_pixels == 0:
                print("WARNING: Image appears to be all white! Text may not be visible.")
        
        # Test the encoding process to verify it works
        try:
            gray = image.convert("L")
            inverted = ImageOps.invert(gray)
            mono = inverted.convert("1")
            # Count white pixels in 1-bit mode (these should print)
            # Note: In PIL 1-bit mode, getpixel() returns 0 or 255, not 0 or 1!
            white_count = sum(1 for y in range(min(10, mono.height)) for x in range(mono.width) if mono.getpixel((x, y)) != 0)
            print(f"Encoding test: First 10 rows have {white_count} white pixels (should print)")
        except Exception as e:
            print(f"Encoding test failed: {e}")
        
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
    
    parser = argparse.ArgumentParser(description="Print text to Niimbot printer")
    parser.add_argument("-m", "--model", 
                       choices=["b1", "b18", "b21", "d11", "d110"],
                       default="b1",
                       help="Printer model")
    parser.add_argument("-t", "--text", 
                       required=True,
                       help="Text to print")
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
                       default=24,
                       help="Font size in points")
    
    args = parser.parse_args()
    
    asyncio.run(print_text(
        text=args.text,
        model=args.model,
        density=args.density,
        quantity=args.quantity,
        font_size=args.font_size
    ))

