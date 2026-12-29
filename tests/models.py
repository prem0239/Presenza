"""No identities or biometric fixtures. Smoke-test the pinned CPU runtime only."""
import numpy as np
from ai_engine.vision import extract, models, unit
from backend.attendance import qr_png
import cv2

image = np.zeros((640,640,3),dtype=np.uint8)
result,timing = extract(image)
assert not result
_,net = models()
descriptor = unit(net.feature(np.full((112,112,3),120,dtype=np.uint8)).reshape(-1))
assert descriptor.shape == (128,)
png = cv2.imdecode(np.frombuffer(qr_png("01234567"),np.uint8),cv2.IMREAD_GRAYSCALE)
assert cv2.QRCodeDetector().detectAndDecode(png)[0] == "01234567"
print("Blank-image detector, SFace inference and QR roundtrip passed.",timing)
