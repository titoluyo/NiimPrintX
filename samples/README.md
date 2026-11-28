# NiimPrintX Sample Scripts

This directory contains sample scripts demonstrating various ways to use NiimPrintX for printing labels.

## Available Scripts

### 1. `print_text.py` - Print Simple Text
Converts text to an image and prints it.

**Usage:**
```bash
python samples/print_text.py -m b1 -t "Hello World"
```

**Options:**
- `-m, --model`: Printer model (b1, b18, b21, d11, d110)
- `-t, --text`: Text to print (required)
- `-d, --density`: Print density 1-5 (default: 3)
- `-n, --quantity`: Number of copies (default: 1)
- `-s, --font-size`: Font size in points (default: 24)

**Example:**
```bash
python samples/print_text.py -m b1 -t "Welcome" -d 4 -n 2
```

---

### 2. `print_image.py` - Print Image File
Prints an existing image file with various options.

**Usage:**
```bash
python samples/print_image.py -i path/to/image.png -m b1
```

**Options:**
- `-i, --image`: Path to image file (required)
- `-m, --model`: Printer model (default: b1)
- `-d, --density`: Print density 1-5 (default: 3)
- `-n, --quantity`: Number of copies (default: 1)
- `-r, --rotate`: Rotation in degrees: 0, 90, 180, 270 (default: 0)
- `--vo, --vertical-offset`: Vertical offset in pixels (default: 0)
- `--ho, --horizontal-offset`: Horizontal offset in pixels (default: 0)

**Example:**
```bash
python samples/print_image.py -i logo.png -m d110 -r 90 -d 4
```

---

### 3. `print_qr_code.py` - Generate and Print QR Code
Generates a QR code and prints it.

**Requirements:** `pip install qrcode[pil]`

**Usage:**
```bash
python samples/print_qr_code.py -d "https://example.com" -m b1
```

**Options:**
- `-d, --data`: Data to encode in QR code (required)
- `-m, --model`: Printer model (default: b1)
- `--density`: Print density 1-5 (default: 3)
- `-n, --quantity`: Number of copies (default: 1)
- `-s, --size`: QR code size in pixels (default: 200)

**Example:**
```bash
python samples/print_qr_code.py -d "https://github.com/labbots/NiimPrintX" -m b1 -s 300
```

---

### 4. `print_barcode.py` - Generate and Print Barcode
Generates a barcode and prints it.

**Requirements:** `pip install python-barcode[pil]`

**Usage:**
```bash
python samples/print_barcode.py -d "123456789012" -m b1
```

**Options:**
- `-d, --data`: Data to encode in barcode (required)
- `-m, --model`: Printer model (default: b1)
- `--density`: Print density 1-5 (default: 3)
- `-n, --quantity`: Number of copies (default: 1)
- `-t, --type`: Barcode type: code128, ean13, ean8, code39 (default: code128)
- `--height`: Barcode height in pixels (default: 50)

**Example:**
```bash
python samples/print_barcode.py -d "123456789012" -m b1 -t code128 --height 60
```

---

### 5. `print_multiline_text.py` - Print Multiline Text
Prints multiple lines of text on a single label.

**Usage:**
```bash
python samples/print_multiline_text.py -m b1 -l "Line 1" "Line 2" "Line 3"
```

**Options:**
- `-m, --model`: Printer model (default: b1)
- `-l, --lines`: Text lines to print (required, separate with spaces)
- `-d, --density`: Print density 1-5 (default: 3)
- `-n, --quantity`: Number of copies (default: 1)
- `-s, --font-size`: Font size in points (default: 20)

**Example:**
```bash
python samples/print_multiline_text.py -m b1 -l "Product Name" "SKU: 12345" "Price: $9.99"
```

---

## Printer Model Specifications

### Width Limits:
- **B1, B18, B21**: Maximum width 384 pixels
- **D11, D110**: Maximum width 240 pixels

### Density Limits:
- **B18, D11, D110**: Maximum density 3
- **B1, B21**: Maximum density 5

---

## Installation Requirements

### Core Requirements (already in NiimPrintX):
- Python 3.12+
- PIL/Pillow
- bleak
- click

### Optional Requirements for Sample Scripts:

**For QR codes:**
```bash
pip install qrcode[pil]
```

**For barcodes:**
```bash
pip install python-barcode[pil]
```

---

## Common Use Cases

### Print a Name Tag
```bash
python samples/print_text.py -m b1 -t "John Doe" -s 30
```

### Print a Product Label with Multiple Lines
```bash
python samples/print_multiline_text.py -m b1 -l "Product Name" "SKU: ABC123" "Price: $19.99"
```

### Print a QR Code for a URL
```bash
python samples/print_qr_code.py -d "https://example.com/product/123" -m b1
```

### Print a Barcode for Inventory
```bash
python samples/print_barcode.py -d "123456789012" -m b1 -t code128
```

### Print an Existing Logo/Image
```bash
python samples/print_image.py -i logo.png -m b1 -d 4
```

---

## Troubleshooting

### "Failed to find device"
- Make sure the printer is powered on
- Ensure Bluetooth is enabled on your computer
- Try running with verbose logging: Add `-vv` to see detailed logs

### "Image width too big"
- The image exceeds the maximum width for your printer model
- Scripts automatically resize images, but you can also resize manually

### "Module not found" errors
- Install required dependencies: `pip install qrcode[pil]` or `pip install python-barcode[pil]`

---

## Contributing

Feel free to add more sample scripts demonstrating other use cases!


