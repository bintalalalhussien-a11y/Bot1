
from PIL import Image, ImageDraw, ImageFont
import os

def create_archive_icon():
    """Create a simple archive icon"""
    # Create a 64x64 image with transparent background
    size = 64
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Draw a folder shape
    folder_color = (52, 152, 219)  # Blue color
    
    # Folder body
    draw.rectangle([8, 20, 56, 52], fill=folder_color)
    
    # Folder tab
    draw.rectangle([8, 16, 32, 20], fill=folder_color)
    
    # Draw some lines to represent files
    line_color = (255, 255, 255)
    for i, y in enumerate([28, 34, 40, 46]):
        width = 32 - (i * 2)
        draw.rectangle([16, y, 16 + width, y + 2], fill=line_color)
    
    # Save the icon
    img.save('archive_icon.png', 'PNG')
    print("📂 Archive icon created successfully!")

if __name__ == "__main__":
    create_archive_icon()
