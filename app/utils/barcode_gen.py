"""Generate barcode / QR data for users"""
import io
import base64
from typing import Optional
import qrcode
from barcode import Code128
from barcode.writer import ImageWriter


def generate_qr_base64(data: str) -> str:
    """Return base64 PNG of QR code"""
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode()


def generate_barcode_base64(data: str) -> str:
    """Return base64 PNG of Code128 barcode"""
    buffer = io.BytesIO()
    code = Code128(data, writer=ImageWriter())
    code.write(buffer)
    return base64.b64encode(buffer.getvalue()).decode()