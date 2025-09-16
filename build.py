import os
import shutil
import sys
import zipfile
from PIL import Image
import logging
import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Tuple

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def process_dna_file(dna_filepath: Path, old_name: str, new_name: str) -> None:
    """Process a DNA file, replacing old_name with new_name."""
    try:
        content = dna_filepath.read_text()
        content = content.replace(old_name, new_name)
        dna_filepath.write_text(content)
        logging.info(f"Processed DNA file: {dna_filepath}")
    except IOError:
        logging.error(f"Unable to process DNA file: {dna_filepath}")

def get_image_dimensions(image_path: Path) -> Optional[Tuple[int, int]]:
    """Get the dimensions of an image."""
    try:
        with Image.open(image_path) as img:
            return img.size
    except IOError:
        logging.error(f"Unable to open image file: {image_path}")
        return None

def resize_and_save_image(source_image: Path, target_path: Path, size: Tuple[int, int]) -> None:
    """Resize the source image and save it to the target path."""
    try:
        with Image.open(source_image) as img:
            resized_img = img.resize(size, Image.LANCZOS)
            resized_img.save(target_path)
        logging.info(f"Resized and saved image to {target_path}")
    except IOError:
        logging.error(f"Unable to process image: {source_image}")

def process_directory(directory_path: Path, old_name: str, new_name: str, source_image: Path) -> Dict[str, Tuple[int, int]]:
    """Process a directory, renaming files and updating content."""
    image_sizes = {}
    for filepath in directory_path.rglob('*'):
        try:
            if filepath.suffix == '.dna':
                process_dna_file(filepath, old_name, new_name)
            
            new_filepath = filepath
            if old_name in filepath.name:
                new_filepath = filepath.with_name(filepath.name.replace(old_name, new_name))
                filepath.rename(new_filepath)
                logging.info(f"Renamed file: {filepath} to {new_filepath}")

            if new_filepath.suffix.lower() in ['.jpg', '.png']:
                size = get_image_dimensions(new_filepath)
                if size:
                    image_sizes[new_filepath] = size
                    resize_and_save_image(source_image, new_filepath, size)

        except OSError as e:
            logging.error(f"Error processing file {filepath}: {str(e)}")
    
    return image_sizes

def create_html(directory: Path, output_dir: Path) -> None:
    """Create an HTML file to verify the process."""
    html_path = output_dir / "index.html"
    try:
        html_content = "<html><body>"
        for image_file in directory.rglob('*.jpg'):
            relative_path = image_file.relative_to(output_dir)
            html_content += f"<h3>{relative_path}</h3><img src='{relative_path}'><br>"
        html_content += "</body></html>"
        html_path.write_text(html_content)
        logging.info(f"Created HTML file: {html_path}")
    except IOError:
        logging.error(f"Unable to create HTML file: {html_path}")

def create_backup(directory: Path) -> Optional[Path]:
    """Create a backup of the given directory."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"{directory.name}_backup_{timestamp}"
    backup_path = directory.parent / backup_name
    try:
        shutil.copytree(directory, backup_path)
        logging.info(f"Created backup: {backup_path}")
        return backup_path
    except OSError as e:
        logging.error(f"Failed to create backup: {str(e)}")
        return None

def main(zip_filepath: Path, image_filepath: Path, create_backup_flag: bool) -> None:
    """Main function to process game background assets."""
    if create_backup_flag:
        backup_path = create_backup(zip_filepath.parent)
        if not backup_path:
            logging.warning("Proceeding without backup")

    extract_path = zip_filepath.parent / zip_filepath.stem
    try:
        with zipfile.ZipFile(zip_filepath) as zip_ref:
            zip_ref.extractall(extract_path)
        logging.info(f"Extracted zip file to: {extract_path}")
    except zipfile.BadZipFile:
        logging.error(f"Invalid zip file: {zip_filepath}")
        return

    old_name = extract_path.name
    new_name = image_filepath.stem

    # Process the entire extracted directory structure
    image_sizes = process_directory(extract_path, old_name, new_name, image_filepath)

    # Rename the root directory if the names are different
    if old_name != new_name:
        new_dir_path = extract_path.parent / new_name
        try:
            if new_dir_path.exists():
                # If the directory already exists, create a unique name
                counter = 1
                while new_dir_path.exists():
                    new_dir_path = extract_path.parent / f"{new_name}_{counter}"
                    counter += 1
            extract_path.rename(new_dir_path)
            logging.info(f"Renamed directory: {extract_path} to {new_dir_path}")
        except OSError as e:
            logging.error(f"Failed to rename directory: {str(e)}")
            new_dir_path = extract_path  # Use the original path if renaming failed
    else:
        new_dir_path = extract_path
        logging.info(f"Directory name unchanged: {new_dir_path}")

    create_html(new_dir_path, Path.cwd())

    logging.info("Processed image sizes:")
    for path, size in image_sizes.items():
        logging.info(f"{path}: {size[0]}x{size[1]}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Process game background assets.")
    parser.add_argument("image_filepath", type=Path, help="Path to the image file")
    parser.add_argument("--zip", dest="zip_filepath", type=Path, help="Path to the zip file (default: Example.zip in the current directory)", default=Path("Example.zip"))
    parser.add_argument("--backup", action="store_true", help="Create a backup before processing")
    args = parser.parse_args()

    if not args.zip_filepath.is_absolute():
        args.zip_filepath = Path.cwd() / args.zip_filepath

    if not args.zip_filepath.exists():
        logging.error(f"Zip file not found: {args.zip_filepath}")
        sys.exit(1)

    if not args.image_filepath.exists():
        logging.error(f"Image file not found: {args.image_filepath}")
        sys.exit(1)

    logging.info(f"Running script with zip_filepath={args.zip_filepath} and image_filepath={args.image_filepath}")
    main(args.zip_filepath, args.image_filepath, args.backup)