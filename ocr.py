import os
import shutil
import pytesseract
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
from PIL import Image, ImageEnhance, ImageOps


def configure_tesseract():
    """Configure automatiquement Tesseract sous Windows, Linux ou macOS."""
    windows_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.exists(windows_path):
        pytesseract.pytesseract.tesseract_cmd = windows_path
    else:
        found = shutil.which("tesseract")
        if found:
            pytesseract.pytesseract.tesseract_cmd = found


configure_tesseract()


def extract_text(image_path):
    """Extraire le texte d'une photo d'annonce avec prétraitement OCR."""
    with Image.open(image_path) as original:
        image = ImageOps.exif_transpose(original)
        image = ImageOps.grayscale(image)
        image = ImageOps.autocontrast(image)
        image = ImageEnhance.Contrast(image).enhance(1.4)

        width, height = image.size
        if width < 1000:
            image = image.resize((width * 2, height * 2))

        try:
            text = pytesseract.image_to_string(
                image, lang="fra+eng", config="--psm 6"
            )
        except pytesseract.TesseractError:
            text = pytesseract.image_to_string(image, config="--psm 6")

    return text


if __name__ == "__main__":
    path = input("Chemin de l'image : ")
    print(extract_text(path))
